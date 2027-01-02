import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)


class FailSafeCacheProxy:

    def __init__(self, label: str = "Cache", backend=None):
        self.label = label
        self._backend = backend

    def _resolve_backend(self):
        return self._backend if self._backend is not None else cache

    def get(self, key: str, default=None):
        try:
            return self._resolve_backend().get(key, default)
        except Exception as err:
            logger.warning("%s get failed (%s): %s", self.label, key, err)
            return default

    def get_typed(self, key: str, expected_type):
        value = self.get(key)
        return value if isinstance(value, expected_type) else None

    def set(self, key: str, value, timeout: int | None = None) -> bool:
        try:
            self._resolve_backend().set(key, value, timeout=timeout)
            return True
        except Exception as err:
            logger.warning("%s set failed (%s): %s", self.label, key, err)
            return False

    def get_many(self, keys: list[str]) -> dict:
        if not keys:
            return {}
        try:
            return self._resolve_backend().get_many(keys) or {}
        except Exception as err:
            logger.warning("%s get_many failed: %s", self.label, err)
            return {}

    def set_many(self, mapping: dict, timeout: int | None = None) -> bool:
        if not mapping:
            return False
        try:
            self._resolve_backend().set_many(mapping, timeout=timeout)
            return True
        except Exception as err:
            logger.warning("%s set_many failed: %s", self.label, err)
            return False

    def delete(self, key: str) -> bool:
        if not key:
            return False
        try:
            self._resolve_backend().delete(key)
            return True
        except Exception as err:
            logger.warning("%s delete failed (%s): %s", self.label, key, err)
            return False

    def delete_prefix(self, prefix: str) -> None:
        if not prefix:
            return
        backend = self._resolve_backend()
        try:
            delete_pattern = getattr(backend, "delete_pattern", None)
            if callable(delete_pattern):
                delete_pattern(f"{prefix}*")
                return
            self._delete_local_prefix(backend, prefix)
        except Exception as err:
            logger.warning("%s delete_prefix failed (%s): %s", self.label, prefix, err)

    @staticmethod
    def _delete_local_prefix(backend, prefix: str) -> None:
        local_store = getattr(backend, "_cache", None)
        if not isinstance(local_store, dict):
            backend.delete(prefix)
            return
        expire_info = getattr(backend, "_expire_info", None)
        matching = [k for k in list(local_store.keys()) if prefix in str(k)]
        for key in matching:
            local_store.pop(key, None)
            if isinstance(expire_info, dict):
                expire_info.pop(key, None)
