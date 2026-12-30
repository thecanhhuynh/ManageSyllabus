import hashlib
import json
import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

DEFAULT_EXPORT_TTL = 900
DEFAULT_PREVIEW_TTL = 300
DEFAULT_MAX_DOCX_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_PDF_BYTES = 10 * 1024 * 1024


class DocxCacheService:

    @classmethod
    def build_export_key(cls, syllabus, template) -> str:
        template_sig = cls._build_template_signature(template)
        revision = getattr(syllabus, "revision", 0) or 0
        return f"docx:export:syl_{syllabus.id}:rev_{revision}:tpl_{template_sig}"

    @classmethod
    def build_pdf_export_key(cls, syllabus, template) -> str:
        template_sig = cls._build_template_signature(template)
        revision = getattr(syllabus, "revision", 0) or 0
        return f"pdf:export:syl_{syllabus.id}:rev_{revision}:tpl_{template_sig}"

    @classmethod
    def build_preview_key(cls, template, syllabus, block_layout: dict | None) -> str:
        payload = {
            "tpl_id": template.id,
            "tpl_name": template.name,
            "syl_id": syllabus.id if syllabus else None,
            "syl_rev": getattr(syllabus, "revision", None) if syllabus else None,
            "layout": block_layout or {},
            "blocks": cls._collect_block_signature(template),
            "cols": cls._collect_custom_column_ids(template),
        }
        digest = cls._hash_payload(payload)
        return f"docx:preview:tpl_{template.id}:h_{digest}"

    @staticmethod
    def _get_typed(key: str, expected_type):
        try:
            value = cache.get(key)
            return value if isinstance(value, expected_type) else None
        except Exception as err:
            logger.warning("DocxCacheService get failed (%s): %s", key, err)
            return None

    @staticmethod
    def _set_safe(key: str, value, ttl: int) -> bool:
        try:
            cache.set(key, value, timeout=ttl)
            return True
        except Exception as err:
            logger.warning("DocxCacheService set failed (%s): %s", key, err)
            return False

    @classmethod
    def get_docx_bytes(cls, key: str) -> bytes | None:
        return cls._get_typed(key, (bytes, bytearray))

    @classmethod
    def set_docx_bytes(
        cls,
        key: str,
        data: bytes,
        ttl: int = DEFAULT_EXPORT_TTL,
        max_bytes: int = DEFAULT_MAX_DOCX_BYTES,
    ) -> bool:
        if not data or len(data) > max_bytes:
            return False
        return cls._set_safe(key, bytes(data), ttl)

    @classmethod
    def get_pdf_bytes(cls, key: str) -> bytes | None:
        return cls._get_typed(key, (bytes, bytearray))

    @classmethod
    def set_pdf_bytes(
        cls,
        key: str,
        data: bytes,
        ttl: int = DEFAULT_EXPORT_TTL,
        max_bytes: int = DEFAULT_MAX_PDF_BYTES,
    ) -> bool:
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
        template = getattr(block, "template", None)
        payload = {
            "tpl_id": block.template_id,
            "tpl_layout": getattr(template, "block_layout", None) if template else None,
            "blk_id": block.id,
            "blk_name": block.name,
            "blk_pos": block.position,
            "blk_xml": getattr(block, "xml_template", "") or "",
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
        return cls._get_typed(key, dict)

    @classmethod
    def set_json(cls, key: str, data: dict, ttl: int = DEFAULT_PREVIEW_TTL) -> None:
        if not isinstance(data, dict):
            return
        cls._set_safe(key, data, ttl)

    @classmethod
    def _build_template_signature(cls, template) -> str:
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
        if not template or not hasattr(template, "blocks"):
            return []
        return list(
            template.blocks.filter(is_active=True)
            .order_by("position", "id")
            .values_list("id", "name", "position", "style_config", "config", "xml_template")
        )

    @staticmethod
    def _collect_custom_column_ids(template) -> list:
        if not template or not hasattr(template, "custom_columns"):
            return []
        return list(
            template.custom_columns.filter(is_active=True)
            .order_by("position", "id")
            .values_list("id", "table_code", "column_label", "column_type", "default_value", "position")
        )

    @staticmethod
    def _hash_payload(payload: dict) -> str:
        raw = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
