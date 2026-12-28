import time
from django.conf import settings
from django.core.cache import cache
from rest_framework.throttling import BaseThrottle

_LOCAL_FALLBACK_STORE: dict[str, tuple[float, float]] = {}


def clear_local_throttle_store() -> None:
    _LOCAL_FALLBACK_STORE.clear()


class TokenBucketThrottle(BaseThrottle):

    scope = "default"
    capacity = 60
    refill_tokens = 60
    refill_period = 60
    refill_type = "greedy"
    key_by = "user"
    only_methods: tuple[str, ...] | None = None

    def __init__(self):
        self._wait_seconds: float | None = None

    def allow_request(self, request, view) -> bool:
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return True
        if self.only_methods and request.method not in self.only_methods:
            return True

        cache_key = self._build_cache_key(request)
        now = time.monotonic()
        state = self._read_state(cache_key)

        if self.refill_type == "intervally":
            allowed, next_state, wait_sec = self._consume_intervally(state, now)
        else:
            allowed, next_state, wait_sec = self._consume_greedy(state, now)

        self._write_state(cache_key, next_state)
        self._wait_seconds = None if allowed else max(1.0, wait_sec)
        return allowed

    def wait(self) -> float | None:
        return self._wait_seconds

    def _build_cache_key(self, request) -> str:
        ident = self._resolve_ident(request)
        return f"tb_rl:{self.scope}:{ident}"

    def _resolve_ident(self, request) -> str:
        user = getattr(request, "user", None)
        if self.key_by == "user" and user and user.is_authenticated:
            return f"user:{user.pk}"
        return f"ip:{self.get_ident(request)}"

    def _consume_greedy(
        self, state: tuple[float, float] | None, now: float
    ) -> tuple[bool, tuple[float, float], float]:
        rate = self.refill_tokens / max(1, self.refill_period)
        if state is None:
            return True, (float(self.capacity - 1), now), 0.0

        prev_tokens, last_ts = state
        elapsed = max(0.0, now - last_ts)
        tokens = min(float(self.capacity), prev_tokens + elapsed * rate)
        if tokens >= 1.0:
            return True, (tokens - 1.0, now), 0.0

        wait_sec = (1.0 - tokens) / rate
        return False, (tokens, now), wait_sec

    def _consume_intervally(
        self, state: tuple[float, float] | None, now: float
    ) -> tuple[bool, tuple[float, float], float]:
        if state is None:
            return True, (float(self.capacity - 1), now), 0.0

        remaining, window_start = state
        elapsed = max(0.0, now - window_start)
        if elapsed >= self.refill_period:
            return True, (float(self.capacity - 1), now), 0.0

        if remaining >= 1.0:
            return True, (remaining - 1.0, window_start), 0.0

        wait_sec = max(1.0, self.refill_period - elapsed)
        return False, (0.0, window_start), wait_sec

    def _read_state(self, cache_key: str) -> tuple[float, float] | None:
        try:
            return cache.get(cache_key)
        except Exception:
            return _LOCAL_FALLBACK_STORE.get(cache_key)

    def _write_state(self, cache_key: str, state: tuple[float, float]) -> None:
        ttl = max(60, int(self.refill_period * 2))
        try:
            cache.set(cache_key, state, timeout=ttl)
        except Exception:
            _LOCAL_FALLBACK_STORE[cache_key] = state


class AuthIntervalThrottle(TokenBucketThrottle):

    scope = "auth_interval"
    capacity = 10
    refill_tokens = 10
    refill_period = 60
    refill_type = "intervally"
    key_by = "ip"


class DocxExportIntervalThrottle(TokenBucketThrottle):

    scope = "docx_export_interval"
    capacity = 10
    refill_tokens = 10
    refill_period = 60
    refill_type = "intervally"
    key_by = "user"


class BulkBroadcastIntervalThrottle(TokenBucketThrottle):

    scope = "bulk_broadcast_interval"
    capacity = 5
    refill_tokens = 5
    refill_period = 60
    refill_type = "intervally"
    key_by = "user"


class PreviewInlineGreedyThrottle(TokenBucketThrottle):

    scope = "preview_inline_greedy"
    capacity = 60
    refill_tokens = 60
    refill_period = 60
    refill_type = "greedy"
    key_by = "user"


class WriteGreedyThrottle(TokenBucketThrottle):

    scope = "write_greedy"
    capacity = 30
    refill_tokens = 30
    refill_period = 60
    refill_type = "greedy"
    key_by = "user"
    only_methods = ("POST", "PUT", "PATCH", "DELETE")


class ReadGreedyThrottle(TokenBucketThrottle):

    scope = "read_greedy"
    capacity = 120
    refill_tokens = 120
    refill_period = 60
    refill_type = "greedy"
    key_by = "user"
    only_methods = ("GET", "HEAD")
