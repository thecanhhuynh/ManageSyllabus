"""Service cache kết quả Export & Preview DOCX trên Redis DB 1 (fail-safe, giới hạn 5MB)."""
import hashlib
import json
import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

DEFAULT_EXPORT_TTL = 900
DEFAULT_PREVIEW_TTL = 300
DEFAULT_MAX_DOCX_BYTES = 5 * 1024 * 1024


class DocxCacheService:
    """Quản lý cache bytes DOCX xuất chính thức và metadata preview theo chữ ký phiên bản."""

    @classmethod
    def build_export_key(cls, syllabus, template) -> str:
        """Tạo cache key tự vô hiệu hóa khi revision đề cương hoặc layout template đổi."""
        template_sig = cls._build_template_signature(template)
        revision = getattr(syllabus, "revision", 0) or 0
        return f"docx:export:syl_{syllabus.id}:rev_{revision}:tpl_{template_sig}"

    @classmethod
    def build_preview_key(cls, template, syllabus, block_layout: dict | None) -> str:
        """Tạo cache key cho bản xem trước template theo nội dung cấu hình gửi lên."""
        payload = {
            "tpl_id": template.id,
            "tpl_name": template.name,
            "syl_id": syllabus.id if syllabus else None,
            "syl_rev": getattr(syllabus, "revision", None) if syllabus else None,
            "layout": block_layout or {},
            "blocks": cls._collect_block_signature(template),
        }
        digest = cls._hash_payload(payload)
        return f"docx:preview:tpl_{template.id}:h_{digest}"

    @classmethod
    def get_docx_bytes(cls, key: str) -> bytes | None:
        """Đọc bytes file DOCX từ Redis cache (fail-safe)."""
        try:
            data = cache.get(key)
            return data if isinstance(data, (bytes, bytearray)) else None
        except Exception as err:
            logger.warning("DocxCacheService get_docx_bytes failed (%s): %s", key, err)
            return None

    @classmethod
    def set_docx_bytes(
        cls,
        key: str,
        data: bytes,
        ttl: int = DEFAULT_EXPORT_TTL,
        max_bytes: int = DEFAULT_MAX_DOCX_BYTES,
    ) -> bool:
        """Lưu bytes DOCX vào Redis nếu kích thước hợp lệ (<= max_bytes)."""
        if not data or len(data) > max_bytes:
            return False
        try:
            cache.set(key, bytes(data), timeout=ttl)
            return True
        except Exception as err:
            logger.warning("DocxCacheService set_docx_bytes failed (%s): %s", key, err)
            return False

    @classmethod
    def get_preview_path(cls, key: str) -> str | None:
        """Lấy đường dẫn file preview đã lưu trên storage từ cache."""
        try:
            value = cache.get(key)
            return value if isinstance(value, str) and value else None
        except Exception as err:
            logger.warning("DocxCacheService get_preview_path failed (%s): %s", key, err)
            return None

    @classmethod
    def set_preview_path(cls, key: str, saved_path: str, ttl: int = DEFAULT_PREVIEW_TTL) -> None:
        """Lưu đường dẫn file preview vào Redis cache với TTL ngắn."""
        if not saved_path:
            return
        try:
            cache.set(key, saved_path, timeout=ttl)
        except Exception as err:
            logger.warning("DocxCacheService set_preview_path failed (%s): %s", key, err)

    @classmethod
    def _build_template_signature(cls, template) -> str:
        """Tính hash ngắn đại diện cho trạng thái hiện tại của template."""
        if not template:
            return "none"
        payload = {
            "id": template.id,
            "pub": str(getattr(template, "layout_published_at", "") or ""),
            "layout": getattr(template, "block_layout", None) or {},
            "blocks": cls._collect_block_signature(template),
            "cols": cls._collect_custom_column_ids(template),
        }
        return cls._hash_payload(payload)

    @staticmethod
    def _collect_block_signature(template) -> list:
        """Lấy danh sách tóm tắt các block đang hoạt động của template."""
        if not template or not hasattr(template, "blocks"):
            return []
        return list(
            template.blocks.filter(is_active=True)
            .order_by("position", "id")
            .values_list("id", "name", "position", "style_config")
        )

    @staticmethod
    def _collect_custom_column_ids(template) -> list:
        """Lấy danh sách ID và nhãn các cột tùy biến đang hoạt động."""
        if not template or not hasattr(template, "custom_columns"):
            return []
        return list(
            template.custom_columns.filter(is_active=True)
            .order_by("position", "id")
            .values_list("id", "column_label", "position")
        )

    @staticmethod
    def _hash_payload(payload: dict) -> str:
        """Băm JSON ổn định thành chuỗi SHA-256 rút gọn 12 ký tự."""
        raw = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
