import redis
import redis.asyncio as aioredis
from django.conf import settings


def get_redis_client(
    db: int | None = None,
    socket_connect_timeout: float = 1.0,
    socket_timeout: float | None = 2.0,
) -> redis.StrictRedis:
    """Tạo kết nối Redis đồng bộ có timeout chống treo request."""
    target_db = settings.REDIS_PUBSUB_DB if db is None else db
    return redis.StrictRedis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=target_db,
        socket_connect_timeout=socket_connect_timeout,
        socket_timeout=socket_timeout,
    )


def get_async_redis_client(
    db: int | None = None,
    socket_connect_timeout: float = 1.0,
    socket_timeout: float | None = None,
) -> aioredis.Redis:
    """Tạo kết nối Redis bất đồng bộ cho ASGI SSE Pub/Sub multiplexer."""
    target_db = settings.REDIS_PUBSUB_DB if db is None else db
    return aioredis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=target_db,
        socket_connect_timeout=socket_connect_timeout,
        socket_timeout=socket_timeout,
    )
