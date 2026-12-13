import redis
from django.conf import settings


def get_redis_client(db: int | None = None) -> redis.StrictRedis:
    target_db = settings.REDIS_PUBSUB_DB if db is None else db
    return redis.StrictRedis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=target_db
    )