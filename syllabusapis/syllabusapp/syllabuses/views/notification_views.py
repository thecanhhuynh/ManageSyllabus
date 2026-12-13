"""Views quản lý thông báo và luồng đồng bộ thời gian thực SSE."""
import logging

from services.redis_client import get_redis_client
from django.http import (
    HttpResponse,
    StreamingHttpResponse,
)

logger = logging.getLogger(__name__)
from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response
from syllabuses.models import Notification
from syllabuses.paginators import NotificationPagination
from syllabuses.serializer import NotificationSerializer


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


def sse_sync_stream(request):
    """Mở luồng SSE lắng nghe sự kiện đồng bộ và thông báo từ Redis."""
    user = _authenticate_sse_request(request)
    if not user:
        return HttpResponse("Unauthorized", status=401)

    user_channel = f"user_notify:{user.id}"

    def event_stream():
        """Lắng nghe các kênh Redis Pub/Sub và phát sự kiện SSE (fail-safe khi Redis tắt)."""
        pubsub = None
        try:
            r = get_redis_client()
            pubsub = r.pubsub()
            pubsub.subscribe('syllabus_sync_channel', 'template_style_channel', user_channel)

            for message in pubsub.listen():
                if message['type'] == 'message':
                    yield f"data: {message['data'].decode('utf-8')}\n\n"
        except Exception as err:
            logger.warning("SSE Redis connection unavailable: %s", err)
            yield ": redis-unavailable\n\n"
        finally:
            if pubsub is not None:
                try:
                    pubsub.close()
                except Exception:
                    pass

    response = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response
