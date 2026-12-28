"""Prometheus metrics cho luồng Server-Sent Events (SSE)."""
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

SSE_ACTIVE_CONNECTIONS = Gauge(
    "sse_active_connections",
    "So ket noi SSE dang mo hien tai tren server.",
)
SSE_CONNECTIONS_TOTAL = Counter(
    "sse_connections_total",
    "Tong so luot thiet lap ket noi SSE theo trang thai.",
    ["status"],
)
SSE_EVENTS_EMITTED_TOTAL = Counter(
    "sse_events_emitted_total",
    "Tong so su kien SSE da duoc day toi client.",
    ["channel", "action"],
)
SSE_EVENTS_DROPPED_TOTAL = Counter(
    "sse_events_dropped_total",
    "Tong so su kien SSE bi huy do slow consumer hoac loi Redis.",
    ["reason"],
)
SSE_CONNECTION_DURATION_SECONDS = Histogram(
    "sse_connection_duration_seconds",
    "Thoi luong duy tri cua moi ket noi SSE (giay).",
    buckets=(1, 5, 15, 30, 60, 300, 900, 1800, 3600),
)
SSE_PUBLISH_PROCESSING_SECONDS = Histogram(
    "sse_publish_processing_seconds",
    "Thoi gian xu ly publish su kien len Redis (giay).",
    ["channel"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)


def normalize_channel_label(channel: str) -> str:
    """Chuẩn hóa tên kênh tránh bùng nổ cardinality trên Prometheus (user_notify:<id> -> user_notify)."""
    if channel and channel.startswith("user_notify:"):
        return "user_notify"
    return channel or "unknown"


def record_connection_attempt(status: str) -> None:
    """Ghi nhận lượt kết nối SSE theo trạng thái (accepted/rejected_auth/rejected_limit)."""
    SSE_CONNECTIONS_TOTAL.labels(status=status).inc()


def record_event_emitted(channel: str, action: str) -> None:
    """Ghi nhận 1 sự kiện đã được phát tới 1 client SSE."""
    SSE_EVENTS_EMITTED_TOTAL.labels(
        channel=normalize_channel_label(channel), action=action
    ).inc()


def record_event_dropped(reason: str) -> None:
    """Ghi nhận 1 sự kiện bị rơi do queue đầy hoặc lỗi broker."""
    SSE_EVENTS_DROPPED_TOTAL.labels(reason=reason).inc()


def observe_publish_latency(channel: str, elapsed_seconds: float) -> None:
    """Ghi nhận thời gian xử lý publish sự kiện lên Redis."""
    SSE_PUBLISH_PROCESSING_SECONDS.labels(
        channel=normalize_channel_label(channel)
    ).observe(elapsed_seconds)


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Xuất toàn bộ metrics hiện tại theo định dạng chuẩn Prometheus."""
    return generate_latest(), CONTENT_TYPE_LATEST
