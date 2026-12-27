import logging
import uuid
from django.conf import settings
from services.cache.redis_client import get_redis_client

logger = logging.getLogger(__name__)

_RELEASE_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""

class RedisDistributedLock:
    def __init__(self, key, timeout = 30):
        self.key = key
        self.timeout = max(1, int(timeout))
        self.token = uuid.uuid4().hex
        self.acquired = False
        self._client = None

    def acquire(self):
        try:
            self._client = get_redis_client(db=settings.REDIS_CACHE_DB)
            result = self._client.set(self.key, self.token, nx=True, ex=self.timeout)
            self.acquired = bool(result)
            return self.acquired
        except Exception as err:
            logger.warning("Redis lock acquire failed (%s), fail-open: %s", self.key, err)
            self.acquired = True
            self._client = None
            return True

    def release(self):
        if not self.acquired or self._client is None:
            return
        try:
            self._client.eval(_RELEASE_LUA, 1, self.key, self.token)
        except Exception as err:
            logger.warning("Redis lock release failed (%s): %s", self.key, err)
        finally:
            self.acquired = False

    def __enter__(self) -> "RedisDistributedLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()