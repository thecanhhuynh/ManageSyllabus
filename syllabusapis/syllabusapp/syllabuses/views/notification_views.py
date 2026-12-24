"""Views quản lý thông báo, luồng SSE bất đồng bộ và Prometheus metrics."""
import asyncio
import logging
import time

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import (
    HttpResponse,
    StreamingHttpResponse,
)
from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response

from services.sse_broker import format_sse_frame, sse_broker
from services.sse_metrics import (
    SSE_ACTIVE_CONNECTIONS,
    SSE_CONNECTION_DURATION_SECONDS,
    record_connection_attempt,
    render_prometheus_metrics,
)
from syllabuses.models import Notification
from syllabuses.paginators import NotificationPagination
from syllabuses.serializer import NotificationSerializer

logger = logging.getLogger(__name__)


def _authenticate_sse_request(request):
    """Xác thực người dùng cho kết nối SSE qua OAuth2 header hoặc query token."""
    from oauth2_provider.contrib.rest_framework import OAuth2Authentication
    from oauth2_provider.models import AccessToken

    auth_result = OAuth2Authentication().authenticate(request)
    if auth_result and auth_result[0] and auth_result[0].is_active:
        return auth_result[0]

    raw_token = request.GET.get('token', '').strip()
    if not raw_token:
        return None

    access_token = AccessToken.objects.select_related('user').filter(token=raw_token).first()
    if not access_token or not access_token.is_valid():
        return None
    if not access_token.user or not access_token.user.is_active:
        return None
    return access_token.user


class NotificationView(viewsets.GenericViewSet):
    """Quản lý thông báo của người dùng đăng nhập (sắp xếp mới nhất, có phân trang)."""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NotificationPagination

    def get_queryset(self):
        """Lấy danh sách thông báo của người dùng hiện tại theo thứ tự mới nhất."""
        return Notification.objects.filter(recipient=self.request.user).order_by('-created_at', '-id')

    def list(self, request, *args, **kwargs):
        """Trả về danh sách thông báo có phân trang kèm số thông báo chưa đọc."""
        queryset = self.get_queryset()
        unread_count = queryset.filter(is_read=False).count()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['unread_count'] = unread_count
            return response
        serializer = self.get_serializer(queryset, many=True)
        return Response({'unread_count': unread_count, 'results': serializer.data})

    @action(detail=True, methods=['patch'], url_path='read')
    def mark_read(self, request, pk=None):
        """Đánh dấu một thông báo là đã đọc và trả về số chưa đọc còn lại."""
        notif = self.get_queryset().filter(pk=pk).first()
        if not notif:
            return Response({'err_msg': 'Không tìm thấy thông báo.'}, status=status.HTTP_404_NOT_FOUND)
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=['is_read'])
        unread_count = self.get_queryset().filter(is_read=False).count()
        data = self.get_serializer(notif).data
        data['unread_count'] = unread_count
        return Response(data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        """Đánh dấu tất cả thông báo chưa đọc của người dùng là đã đọc."""
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'updated_count': updated, 'unread_count': 0}, status=status.HTTP_200_OK)


class _ManagedSseStream:
    """Async iterable bọc luồng SSE đảm bảo giải phóng metrics và broker ngay khi đóng."""

    def __init__(self, user_id: int, channels: tuple[str, ...], queue: asyncio.Queue):
        self._user_id = user_id
        self._channels = channels
        self._queue = queue
        self._started_at = time.monotonic()
        self._heartbeat_sec = getattr(settings, "SSE_HEARTBEAT_SECONDS", 20.0)
        self._connected_sent = False
        self._released = False
        SSE_ACTIVE_CONNECTIONS.inc()

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        if self._released:
            raise StopAsyncIteration
        if not self._connected_sent:
            self._connected_sent = True
            return ": connected\n\n"
        try:
            _, raw_data = await asyncio.wait_for(
                self._queue.get(), timeout=self._heartbeat_sec
            )
            return format_sse_frame(raw_data)
        except asyncio.TimeoutError:
            return ": keep-alive\n\n"
        except asyncio.CancelledError:
            await self.aclose()
            raise StopAsyncIteration

    async def aclose(self) -> None:
        """Giải phóng gauge, ghi thời lượng kết nối và hủy đăng ký broker (idempotent)."""
        if self._released:
            return
        self._released = True
        SSE_ACTIVE_CONNECTIONS.dec()
        SSE_CONNECTION_DURATION_SECONDS.observe(time.monotonic() - self._started_at)
        await sse_broker.unsubscribe(self._user_id, self._channels, self._queue)

    def close(self) -> None:
        """Hook đồng bộ cho Django StreamingHttpResponse.close() khi ASGI ngắt kết nối."""
        if self._released:
            return
        self._released = True
        SSE_ACTIVE_CONNECTIONS.dec()
        SSE_CONNECTION_DURATION_SECONDS.observe(time.monotonic() - self._started_at)
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(
                sse_broker.unsubscribe(self._user_id, self._channels, self._queue)
            )
        except RuntimeError:
            pass


async def sse_sync_stream(request):
    """Mở luồng SSE bất đồng bộ lắng nghe Redis Pub/Sub qua in-process multiplexer."""
    user = await sync_to_async(_authenticate_sse_request)(request)
    if not user:
        record_connection_attempt("rejected_auth")
        return HttpResponse("Unauthorized", status=401)

    channels = ("syllabus_sync_channel", "template_style_channel", f"user_notify:{user.id}")
    queue = await sse_broker.subscribe(user.id, channels)
    if queue is None:
        record_connection_attempt("rejected_limit")
        return HttpResponse("Too Many SSE Connections", status=429)

    record_connection_attempt("accepted")
    response = StreamingHttpResponse(
        _ManagedSseStream(user.id, channels, queue),
        content_type="text/event-stream",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


def prometheus_metrics_view(request):
    """Xuất Prometheus metrics nội bộ phục vụ giám sát hiệu năng."""
    if not getattr(settings, "METRICS_ENABLED", True):
        return HttpResponse("Metrics disabled", status=404)
    payload, content_type = render_prometheus_metrics()
    return HttpResponse(payload, content_type=content_type)
