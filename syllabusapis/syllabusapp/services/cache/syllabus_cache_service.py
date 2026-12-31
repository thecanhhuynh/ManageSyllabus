"""Service cache JSON chi tiết đề cương trên Redis DB 1 với invalidation O(1)."""
import uuid

from django.core.cache import cache

from services.cache.fail_safe_cache_proxy import FailSafeCacheProxy

_syllabus_cache = FailSafeCacheProxy(label="SyllabusCacheService")

DEFAULT_DETAIL_TTL = 300
VERSION_TOKEN_TTL = 86400


class SyllabusCacheService:
    """Quản lý cache response GET /syllabuses/<id>/ theo (syllabus_id, revision, template_version)."""

    @staticmethod
    def _syllabus_ver_key(syllabus_id: int) -> str:
        return f"syllabus:ver:{syllabus_id}"

    @staticmethod
    def _template_ver_key(template_id: int) -> str:
        return f"template:ver:{template_id}"

    @staticmethod
    def _rotate_version_key(key: str) -> None:
        _syllabus_cache.set(key, uuid.uuid4().hex[:12], timeout=VERSION_TOKEN_TTL)

    @classmethod
    def build_detail_key(
        cls,
        syllabus_id: int,
        revision: int | None,
        template_id: int | None,
    ) -> str:
        """Tạo cache key tự vô hiệu hóa khi syllabus hoặc template thay đổi."""
        ver_keys = [cls._syllabus_ver_key(syllabus_id)]
        if template_id:
            ver_keys.append(cls._template_ver_key(template_id))

        versions = cls._get_many_safe(ver_keys)
        syl_ver = versions.get(ver_keys[0], "0")
        tpl_ver = versions.get(ver_keys[1], "0") if template_id else "none"
        rev = revision or 0
        return f"syllabus:detail:{syllabus_id}:rev:{rev}:sv:{syl_ver}:tv:{tpl_ver}"

    @classmethod
    def get_detail(
        cls,
        syllabus_id: int,
        revision: int | None,
        template_id: int | None,
    ) -> dict | None:
        """Đọc JSON chi tiết đề cương từ Redis cache (fail-safe)."""
        key = cls.build_detail_key(syllabus_id, revision, template_id)
        return _syllabus_cache.get_typed(key, dict)

    @classmethod
    def set_detail(
        cls,
        syllabus_id: int,
        revision: int | None,
        template_id: int | None,
        data: dict,
        ttl: int = DEFAULT_DETAIL_TTL,
    ) -> bool:
        """Lưu JSON chi tiết đề cương lên Redis cache (fail-safe)."""
        if not isinstance(data, dict):
            return False
        key = cls.build_detail_key(syllabus_id, revision, template_id)
        return _syllabus_cache.set(key, data, timeout=ttl)

    @classmethod
    def invalidate_syllabus(cls, syllabus_id: int | None) -> None:
        """Vô hiệu hóa cache của 1 đề cương trong O(1) bằng cách đổi token phiên bản."""
        if not syllabus_id:
            return
        cls._rotate_version_key(cls._syllabus_ver_key(syllabus_id))

    @classmethod
    def invalidate_syllabuses(cls, syllabus_ids: list[int]) -> None:
        """Vô hiệu hóa cache hàng loạt nhiều đề cương trong 1 round-trip Redis."""
        if not syllabus_ids:
            return
        token = uuid.uuid4().hex[:12]
        mapping = {cls._syllabus_ver_key(sid): token for sid in syllabus_ids if sid}
        _syllabus_cache.set_many(mapping, timeout=VERSION_TOKEN_TTL)

    @classmethod
    def invalidate_template(cls, template_id: int | None) -> None:
        """Vô hiệu hóa toàn bộ cache đề cương thuộc 1 template trong O(1)."""
        if not template_id:
            return
        cls._rotate_version_key(cls._template_ver_key(template_id))

    @staticmethod
    def _get_many_safe(keys: list[str]) -> dict:
        """Đọc nhiều version token cùng lúc (fail-safe)."""
        return _syllabus_cache.get_many(keys)
