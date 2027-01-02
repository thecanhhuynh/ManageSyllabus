from django.core.cache import cache
from rest_framework.response import Response

from services.cache.fail_safe_cache_proxy import FailSafeCacheProxy

_catalog_cache = FailSafeCacheProxy(label="CatalogCacheService")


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
        _catalog_cache.delete(key)

    @classmethod
    def invalidate_prefix(cls, prefix) -> None:
        _catalog_cache.delete_prefix(prefix)

    @staticmethod
    def _get_safe(key):
        return _catalog_cache.get(key)

    @staticmethod
    def _set_safe(key, data, timeout) -> None:
        _catalog_cache.set(key, data, timeout=timeout)


class CachedCatalogMixin:
    cache_prefix: str = ""
    cache_timeout: int = 600
    cache_bypass_params: tuple[str, ...] = ("q", "search", "faculty", "major", "subject")

    def _should_bypass_cache(self, request) -> bool:
        return any(request.query_params.get(p) for p in self.cache_bypass_params)

    def _build_list_cache_key(self, request) -> str:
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