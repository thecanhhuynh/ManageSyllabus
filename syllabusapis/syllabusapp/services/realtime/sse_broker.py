"""Async Redis Pub/Sub multiplexer cho luồng SSE (1 kết nối Redis/process)."""
import asyncio
import json
import logging
from collections import defaultdict

from django.conf import settings

from services.cache.redis_client import get_async_redis_client
from services.realtime.sse_metrics import (
    record_event_dropped,
    record_event_emitted,
)

logger = logging.getLogger(__name__)

SSE_RETRY_MS = 3000


def _decode_value(value) -> str:
    """Chuyển bytes từ Redis sang chuỗi UTF-8 an toàn."""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _extract_event_meta(raw_data: str) -> tuple[str | None, str]:
    """Trích xuất event_id và action từ JSON payload (nếu hợp lệ)."""
    try:
        parsed = json.loads(raw_data)
    except (TypeError, ValueError):
        return None, "raw"
    if not isinstance(parsed, dict):
        return None, "raw"
    event_id = parsed.get("event_id")
    action = str(parsed.get("action") or "unknown")
    return (str(event_id) if event_id else None), action


def format_sse_frame(raw_data: str) -> str:
    """Định dạng chuẩn W3C SSE frame kèm id và retry directive."""
    event_id, _ = _extract_event_meta(raw_data)
    lines = []
    if event_id:
        lines.append(f"id: {event_id}")
    lines.append(f"retry: {SSE_RETRY_MS}")
    lines.append(f"data: {raw_data}")
    return "\n".join(lines) + "\n\n"


class SseBroker:
    """Bộ ghép kênh Redis Pub/Sub in-process dùng chung 1 kết nối async Redis."""

    def __init__(self) -> None:
        self._channels: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._user_counts: dict[int, int] = defaultdict(int)
        self._lock: asyncio.Lock | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._redis = None
        self._pubsub = None
        self._reader_task: asyncio.Task | None = None

    def _get_lock(self) -> asyncio.Lock:
        """Khởi tạo asyncio.Lock gắn với event loop hiện tại."""
        current_loop = asyncio.get_running_loop()
        if self._lock is None or self._loop is not current_loop:
            self._lock = asyncio.Lock()
            self._loop = current_loop
        return self._lock

    def active_user_connections(self, user_id: int) -> int:
        """Trả về số kết nối SSE đang hoạt động của một user trên process này."""
        return self._user_counts.get(user_id, 0)

    async def subscribe(
        self,
        user_id: int,
        channels: tuple[str, ...],
        max_per_user: int | None = None,
    ) -> asyncio.Queue | None:
        """Đăng ký 1 client vào các kênh Redis; trả về None nếu vượt connection cap."""
        cap = (
            getattr(settings, "SSE_MAX_CONNECTIONS_PER_USER", 5)
            if max_per_user is None
            else max_per_user
        )
        queue_size = getattr(settings, "SSE_QUEUE_MAX_SIZE", 100)

        async with self._get_lock():
            if cap > 0 and self._user_counts[user_id] >= cap:
                return None

            queue: asyncio.Queue = asyncio.Queue(maxsize=queue_size)
            new_channels = [ch for ch in channels if not self._channels[ch]]
            for ch in channels:
                self._channels[ch].add(queue)
            self._user_counts[user_id] += 1

            await self._ensure_pubsub_subscribed(new_channels)
            return queue

    async def unsubscribe(
        self,
        user_id: int,
        channels: tuple[str, ...],
        queue: asyncio.Queue,
    ) -> None:
        """Hủy đăng ký client và giải phóng kênh Redis nếu không còn subscriber."""
        async with self._get_lock():
            empty_channels = []
            for ch in channels:
                subscribers = self._channels.get(ch)
                if not subscribers:
                    continue
                subscribers.discard(queue)
                if not subscribers:
                    del self._channels[ch]
                    empty_channels.append(ch)

            if self._user_counts.get(user_id, 0) > 1:
                self._user_counts[user_id] -= 1
            else:
                self._user_counts.pop(user_id, None)

            await self._unsubscribe_redis_channels(empty_channels)

    async def _ensure_pubsub_subscribed(self, new_channels: list[str]) -> None:
        """Đảm bảo kết nối Redis Pub/Sub và reader task đang chạy."""
        if self._pubsub is None:
            self._redis = get_async_redis_client(
                socket_connect_timeout=1.0, socket_timeout=None
            )
            self._pubsub = self._redis.pubsub()

        if new_channels:
            try:
                await self._pubsub.subscribe(*new_channels)
            except Exception as err:
                logger.warning("SSE Redis subscribe error: %s", err)
                record_event_dropped("redis_subscribe_error")

        if self._reader_task is None or self._reader_task.done():
            self._reader_task = asyncio.create_task(self._reader_loop())

    async def _unsubscribe_redis_channels(self, empty_channels: list[str]) -> None:
        """Gỡ các kênh không còn client lắng nghe khỏi Redis Pub/Sub."""
        if not empty_channels or self._pubsub is None:
            return
        try:
            await self._pubsub.unsubscribe(*empty_channels)
        except Exception as err:
            logger.warning("SSE Redis unsubscribe warning: %s", err)

    async def _reader_loop(self) -> None:
        """Vòng lặp đọc duy nhất từ Redis Pub/Sub và fan-out sang các queue client."""
        backoff = 0.5
        while self._channels:
            try:
                if self._pubsub is None:
                    await self._reconnect_pubsub()
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                backoff = 0.5
                if not message or message.get("type") != "message":
                    continue
                channel = _decode_value(message.get("channel", ""))
                raw_data = _decode_value(message.get("data", ""))
                self.dispatch_message(channel, raw_data)
            except asyncio.CancelledError:
                break
            except Exception as err:
                logger.warning("SSE Redis reader loop error: %s", err)
                record_event_dropped("redis_connection_error")
                await self._close_pubsub_safe()
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 10.0)

    async def _reconnect_pubsub(self) -> None:
        """Kết nối lại Redis Pub/Sub và khôi phục toàn bộ kênh đang đăng ký."""
        self._redis = get_async_redis_client(
            socket_connect_timeout=1.0, socket_timeout=None
        )
        self._pubsub = self._redis.pubsub()
        active_channels = list(self._channels.keys())
        if active_channels:
            await self._pubsub.subscribe(*active_channels)

    def dispatch_message(self, channel: str, raw_data: str) -> int:
        """Phân phối 1 message tới tất cả queue đang lắng nghe kênh; trả về số client nhận."""
        subscribers = list(self._channels.get(channel, ()))
        if not subscribers:
            return 0
        _, action = _extract_event_meta(raw_data)
        delivered = 0
        for queue in subscribers:
            try:
                queue.put_nowait((channel, raw_data))
                record_event_emitted(channel, action)
                delivered += 1
            except asyncio.QueueFull:
                record_event_dropped("slow_consumer_queue_full")
        return delivered

    async def _close_pubsub_safe(self) -> None:
        """Đóng kết nối Pub/Sub và Redis client an toàn."""
        if self._pubsub is not None:
            try:
                await self._pubsub.close()
            except Exception:
                pass
            self._pubsub = None
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None

    async def reset(self) -> None:
        """Dọn dẹp toàn bộ trạng thái broker (dùng khi shutdown hoặc unit test)."""
        if self._reader_task is not None and not self._reader_task.done():
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass
        self._reader_task = None
        self._channels.clear()
        self._user_counts.clear()
        await self._close_pubsub_safe()


sse_broker = SseBroker()
