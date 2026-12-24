import logging
from django.core.cache import cache
from rest_framework.response import Response
logger = logging.getLogger(__name__)

class CatalogCacheService:
    @classmethod
    def get_or_set(cls, key, loader_fn, timeout: int = 600):
        cached = cls._get_safe(key)
        if cached is not None:
            return cached

        data = loader_fn()
        cls._set_safe(key, data, timeout)
        return data

    @classmethod
    def invalidate(cls, key) -> None:
        """Xóa 1 cache key cụ thể"""
        if not key:
            return
        try:
            cache.delete(key)
        except Exception as err:
            logger.warning("Redis cache delete failed (%s): %s", key, err)

    @classmethod
    def invalidate_prefix(cls, prefix) -> None:
        """Xóa toàn bộ cache key theo tiền tố (hỗ trợ django_redis delete_pattern)."""
        if not prefix:
            return
        try:
            delete_pattern = getattr(cache, "delete_pattern", None)
            if callable(delete_pattern):
                delete_pattern(f"{prefix}*")
                return
            local_store = getattr(cache, "_cache", None)
            if isinstance(local_store, dict):
                expire_info = getattr(cache, "_expire_info", None)
                matching = [k for k in list(local_store.keys()) if prefix in str(k)]
                for key in matching:
                    local_store.pop(key, None)
                    if isinstance(expire_info, dict):
                        expire_info.pop(key, None)
                return
            cache.delete(prefix)
        except Exception as err:
            logger.warning("Redis cache invalidate_prefix failed (%s): %s", prefix, err)

    @staticmethod
    def _get_safe(key):
        try:
            return cache.get(key=key)
        except Exception as err:
            logger.warning("Redis cache get failed (%s): %s", key, err)
            return None

    @staticmethod
    def _set_safe(key, data, timeout) -> None:
        try:
            cache.set(key, data, timeout)
        except Exception as err:
            logger.warning("Redis cache set failed (%s): %s", key, err)


class CachedCatalogMixin:
    """Mixin tự động cache GET list (khi không lọc/tìm) và xóa cache khi có thao tác ghi."""
    cache_prefix: str = ""
    cache_timeout: int = 600
    cache_bypass_params: tuple[str, ...] = ("q", "search", "faculty", "major", "subject")

    def _should_bypass_cache(self, request) -> bool:
        """Bỏ qua cache nếu request có tham số tìm kiếm hoặc lọc."""
        return any(request.query_params.get(p) for p in self.cache_bypass_params)

    def _build_list_cache_key(self, request) -> str:
        """Tạo cache key theo prefix, trang hiện tại và kích thước trang."""
        page = request.query_params.get("page", "1")
        page_size = request.query_params.get("page_size", "")
        return f"{self.cache_prefix}:p{page}:ps{page_size}"

    def list(self, request, *args, **kwargs):
        if not self.cache_prefix or self._should_bypass_cache(request):
            return super().list(request, *args, **kwargs)

        key = self._build_list_cache_key(request=request)
        data = CatalogCacheService.get_or_set(
            key,
            lambda: super(CachedCatalogMixin, self).list(request, *args, **kwargs).data,
            timeout=self.cache_timeout
        )
        return Response(data=data)

    def invalidate_catalog_cache(self) -> None:
        """Xóa toàn bộ các trang cache thuộc danh mục hiện tại."""
        if self.cache_prefix:
            CatalogCacheService.invalidate_prefix(f"{self.cache_prefix}:")

    def perform_create(self, serializer):
        super().perform_create(serializer)
        self.invalidate_catalog_cache()

    def perform_update(self, serializer):
        super().perform_update(serializer)
        self.invalidate_catalog_cache()

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        self.invalidate_catalog_cache()