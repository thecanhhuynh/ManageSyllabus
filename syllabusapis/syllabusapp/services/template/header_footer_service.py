import logging
import os
import time
from django.core.files.storage import default_storage

from handlers.header_footer_validator import validate_header_footer_config

logger = logging.getLogger(__name__)

ALLOWED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_LOGO_SIZE_BYTES = 5 * 1024 * 1024


class TemplateHeaderFooterService:

    @staticmethod
    def get_config(template) -> dict:
        return (template.block_layout or {}).get("header_footer", {})

    @staticmethod
    def update_config(template, hf_data: dict) -> tuple[dict | None, str | None]:
        is_valid, err_msg = validate_header_footer_config(hf_data)
        if not is_valid:
            return None, err_msg

        block_layout = dict(template.block_layout or {})
        block_layout["header_footer"] = hf_data
        template.block_layout = block_layout
        template.save(update_fields=["block_layout"])
        return hf_data, None

    @classmethod
    def upload_logo(cls, template, logo_file) -> tuple[str | None, str | None]:
        if not logo_file:
            return None, "Vui lòng chọn tệp ảnh logo."

        ext = os.path.splitext(logo_file.name)[1].lower()
        if ext not in ALLOWED_LOGO_EXTENSIONS:
            return None, f"Định dạng ảnh không được hỗ trợ: {ext}."

        if logo_file.size > MAX_LOGO_SIZE_BYTES:
            return None, "Dung lượng tệp vượt quá giới hạn tối đa (5MB)."

        old_hf = cls.get_config(template)
        old_logo_url = old_hf.get("header", {}).get("logo_url") or old_hf.get("logo_url")

        filename = f"logo_{template.id}_{int(time.time())}{ext}"
        relative_path = os.path.join("templates", "logos", filename)
        saved_path = default_storage.save(relative_path, logo_file)
        logo_url = f"/media/{saved_path.replace(os.sep, '/')}"

        cls.update_template_logo(template, logo_url)
        if old_logo_url and old_logo_url != logo_url:
            cls.delete_logo_by_url(old_logo_url)
        return logo_url, None

    @classmethod
    def delete_logo(cls, template) -> tuple[bool, str | None]:
        hf = cls.get_config(template)
        logo_url = hf.get("header", {}).get("logo_url") or hf.get("logo_url")
        if not logo_url:
            return False, "Không có logo để xóa."

        cls.delete_logo_by_url(logo_url)
        cls.update_template_logo(template, None)
        return True, None

    @staticmethod
    def delete_logo_by_url(logo_url: str) -> None:
        try:
            rel = logo_url.lstrip("/")
            if rel.startswith("media/"):
                rel = rel[6:]
            if rel and default_storage.exists(rel):
                default_storage.delete(rel)
        except Exception:
            logger.exception("Failed to delete logo file")

    @staticmethod
    def update_template_logo(template, logo_url: str | None) -> None:
        layout = dict(template.block_layout or {})
        hf = dict(layout.get("header_footer") or {})
        header = dict(hf.get("header") or {})
        header["logo_url"] = logo_url
        hf["header"] = header
        layout["header_footer"] = hf
        template.block_layout = layout
        template.save(update_fields=["block_layout"])
