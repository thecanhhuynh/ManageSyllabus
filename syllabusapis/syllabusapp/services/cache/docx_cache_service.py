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

    @staticmethod
    def _get_typed(key: str, expected_type):
        """Đọc giá trị từ Redis cache và kiểm tra kiểu dữ liệu (fail-safe)."""
        try:
            value = cache.get(key)
            return value if isinstance(value, expected_type) else None
        except Exception as err:
            logger.warning("DocxCacheService get failed (%s): %s", key, err)
            return None

    @staticmethod
    def _set_safe(key: str, value, ttl: int) -> bool:
        """Ghi giá trị lên Redis cache kèm TTL (fail-safe)."""
        try:
            cache.set(key, value, timeout=ttl)
            return True
        except Exception as err:
            logger.warning("DocxCacheService set failed (%s): %s", key, err)
            return False

    @classmethod
    def get_docx_bytes(cls, key: str) -> bytes | None:
        """Đọc bytes file DOCX từ Redis cache (fail-safe)."""
        return cls._get_typed(key, (bytes, bytearray))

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
        return cls._set_safe(key, bytes(data), ttl)

    @classmethod
    def build_inline_preview_key(
        cls,
        block,
        style_config: dict | None,
        custom_columns,
        object_ids,
        with_context: bool,
        block_config: dict | None,
        syllabus_id=None,
    ) -> str:
        """Tạo cache key cho preview-inline AST của 1 TemplateBlock."""
        template = getattr(block, "template", None)
        payload = {
            "tpl_id": block.template_id,
            "tpl_layout": getattr(template, "block_layout", None) if template else None,
            "blk_id": block.id,
            "blk_name": block.name,
            "blk_pos": block.position,
            "blk_xml": getattr(block, "xml_snippet", "") or "",
            "style": style_config if style_config is not None else (block.style_config or {}),
            "cols": custom_columns or [],
            "obj_ids": object_ids,
            "ctx": bool(with_context),
            "cfg": block_config if block_config is not None else (block.config or {}),
            "syl_id": syllabus_id,
        }
        digest = cls._hash_payload(payload)
        return f"docx:inline:tpl_{block.template_id}:blk_{block.id}:h_{digest}"

    @classmethod
    def get_json(cls, key: str):
        """Đọc dữ liệu JSON/dict đã cache trên Redis (fail-safe)."""
        return cls._get_typed(key, dict)

    @classmethod
    def set_json(cls, key: str, data: dict, ttl: int = DEFAULT_PREVIEW_TTL) -> None:
        """Lưu dữ liệu JSON/dict lên Redis với TTL ngắn (fail-safe)."""
        if not isinstance(data, dict):
            return
        cls._set_safe(key, data, ttl)

    @classmethod
    def get_preview_path(cls, key: str) -> str | None:
        """Lấy đường dẫn file preview đã lưu trên storage từ cache."""
        value = cls._get_typed(key, str)
        return value or None

    @classmethod
    def set_preview_path(cls, key: str, saved_path: str, ttl: int = DEFAULT_PREVIEW_TTL) -> None:
        """Lưu đường dẫn file preview vào Redis cache với TTL ngắn."""
        if not saved_path:
            return
        cls._set_safe(key, saved_path, ttl)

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
