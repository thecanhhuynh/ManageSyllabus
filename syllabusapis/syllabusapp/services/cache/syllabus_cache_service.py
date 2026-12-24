"""Service cache JSON chi tiết đề cương trên Redis DB 1 với invalidation O(1)."""
import logging
import uuid

from django.core.cache import cache

logger = logging.getLogger(__name__)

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
        try:
            value = cache.get(key)
            return value if isinstance(value, dict) else None
        except Exception as err:
            logger.warning("SyllabusCacheService get failed (%s): %s", key, err)
            return None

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
        try:
            cache.set(key, data, timeout=ttl)
            return True
        except Exception as err:
            logger.warning("SyllabusCacheService set failed (%s): %s", key, err)
            return False

    @classmethod
    def invalidate_syllabus(cls, syllabus_id: int | None) -> None:
        """Vô hiệu hóa cache của 1 đề cương trong O(1) bằng cách đổi token phiên bản."""
        if not syllabus_id:
            return
        try:
            cache.set(
                cls._syllabus_ver_key(syllabus_id),
                uuid.uuid4().hex[:12],
                timeout=VERSION_TOKEN_TTL,
            )
        except Exception as err:
            logger.warning("SyllabusCacheService invalidate syllabus failed: %s", err)

    @classmethod
    def invalidate_syllabuses(cls, syllabus_ids: list[int]) -> None:
        """Vô hiệu hóa cache hàng loạt nhiều đề cương trong 1 round-trip Redis."""
        if not syllabus_ids:
            return
        token = uuid.uuid4().hex[:12]
        mapping = {cls._syllabus_ver_key(sid): token for sid in syllabus_ids if sid}
        if not mapping:
            return
        try:
            cache.set_many(mapping, timeout=VERSION_TOKEN_TTL)
        except Exception as err:
            logger.warning("SyllabusCacheService bulk invalidate failed: %s", err)

    @classmethod
    def invalidate_template(cls, template_id: int | None) -> None:
        """Vô hiệu hóa toàn bộ cache đề cương thuộc 1 template trong O(1)."""
        if not template_id:
            return
        try:
            cache.set(
                cls._template_ver_key(template_id),
                uuid.uuid4().hex[:12],
                timeout=VERSION_TOKEN_TTL,
            )
        except Exception as err:
            logger.warning("SyllabusCacheService invalidate template failed: %s", err)

    @staticmethod
    def _get_many_safe(keys: list[str]) -> dict:
        """Đọc nhiều version token cùng lúc (fail-safe)."""
        try:
            return cache.get_many(keys) or {}
        except Exception as err:
            logger.warning("SyllabusCacheService get_many failed: %s", err)
            return {}
