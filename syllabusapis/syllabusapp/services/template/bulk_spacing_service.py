"""Service áp dụng và hoàn tác định dạng hàng loạt (Bulk Spacing & Rollback Engine)."""
from django.db import transaction
from django.db.models import Q

from syllabuses.models import TemplateBlock, TemplateMainSection


class TemplateBulkSpacingService:
    """Quản lý lọc phạm vi block, sao lưu snapshot, áp dụng và hoàn tác định dạng hàng loạt."""

    BULK_SPACING_KEYS = {"line_spacing", "space_before_pt", "space_after_pt"}
    BULK_STYLE_KEYS = {
        "font_name",
        "font_size_pt",
        "alignment",
        "bold",
        "italic",
        "underline",
        "color",
        "line_spacing",
        "space_before_pt",
        "space_after_pt",
    }

    @classmethod
    def parse_payload(cls, data: dict) -> tuple[dict, dict, str | None]:
        """Phân tích và kiểm tra payload định dạng hàng loạt cho block."""
        if data.get("reset_default"):
            reset_title = bool(data.get("reset_title", True))
            reset_content = bool(data.get("reset_content", True))
            if not reset_title and not reset_content:
                return {}, {}, "Vui lòng chọn ít nhất một phần cần khôi phục mặc định."
            return {}, {}, None

        spacing = data.get("spacing")
        title_raw = data.get("title_style")
        content_raw = data.get("content_style")

        if spacing is not None:
            if not isinstance(spacing, dict) or not spacing or not set(spacing.keys()).issubset(cls.BULK_SPACING_KEYS):
                return {}, {}, "spacing không hợp lệ."

        if title_raw is not None and (not isinstance(title_raw, dict) or not set(title_raw.keys()).issubset(cls.BULK_STYLE_KEYS)):
            return {}, {}, "title_style không hợp lệ."

        if content_raw is not None and (not isinstance(content_raw, dict) or not set(content_raw.keys()).issubset(cls.BULK_STYLE_KEYS)):
            return {}, {}, "content_style không hợp lệ."

        base_spacing = dict(spacing or {})
        title_updates = {**base_spacing, **(title_raw or {})}
        content_updates = {**base_spacing, **(content_raw or {})}
        if not title_updates and not content_updates:
            return {}, {}, "Vui lòng chọn ít nhất một thuộc tính định dạng."
        return title_updates, content_updates, None

    @classmethod
    def execute_bulk(cls, template, data: dict) -> tuple[dict | None, str | None]:
        """Thực thi xem trước (dry_run), áp dụng hoặc khôi phục định dạng hàng loạt."""
        title_updates, content_updates, err = cls.parse_payload(data)
        if err:
            return None, err

        scope = data.get("scope", "all")
        scope_value = data.get("scope_value")
        overwrite = bool(data.get("overwrite", True))
        dry_run = bool(data.get("dry_run", False))
        reset_default = bool(data.get("reset_default", False))

        blocks = list(cls.get_blocks_for_scope(template, scope, scope_value))
        affected = [
            {"id": b.id, "code": b.code, "name": b.name, "block_type": b.block_type}
            for b in blocks
        ]

        if dry_run:
            return {"dry_run": True, "updated_count": len(blocks), "affected_blocks": affected}, None

        if reset_default:
            updated_count = cls.apply_reset(
                template,
                blocks,
                bool(data.get("reset_title", True)),
                bool(data.get("reset_content", True)),
            )
        else:
            updated_count = cls.apply_style(template, blocks, title_updates, content_updates, overwrite)

        return {
            "dry_run": False,
            "updated_count": updated_count,
            "affected_blocks": affected,
            "can_rollback": updated_count > 0,
        }, None

    @staticmethod
    def rollback(template) -> tuple[int | None, str | None]:
        """Hoàn tác lần áp dụng định dạng hàng loạt gần nhất từ snapshot."""
        layout = dict(template.block_layout or {})
        snapshot = layout.get("bulk_spacing_backup")
        if not snapshot:
            return None, "Không có snapshot để hoàn tác."

        restored = 0
        with transaction.atomic():
            for block_id_str, style_config in snapshot.items():
                try:
                    block = TemplateBlock.objects.get(id=int(block_id_str), template=template)
                except TemplateBlock.DoesNotExist:
                    continue
                block.style_config = style_config
                block.save(update_fields=["style_config"])
                restored += 1

            del layout["bulk_spacing_backup"]
            template.block_layout = layout
            template.save(update_fields=["block_layout"])

        return restored, None

    @staticmethod
    def get_blocks_for_scope(template, scope: str, scope_value):
        """Lọc danh sách block thuộc phạm vi áp dụng định dạng hàng loạt."""
        qs = TemplateBlock.objects.filter(template=template, is_active=True)
        if scope == "main_section" and scope_value:
            try:
                ms = TemplateMainSection.objects.get(id=scope_value, template=template)
            except TemplateMainSection.DoesNotExist:
                return qs.none()
            sub_codes = list(ms.sub_sections.values_list("code", flat=True))
            return qs.filter(
                Q(code__in=sub_codes)
                | Q(config__code__in=sub_codes)
                | Q(config__table_code__in=sub_codes)
            )

        if scope == "block_type" and scope_value:
            return qs.filter(block_type=scope_value)

        if scope == "selected":
            if not isinstance(scope_value, list) or not scope_value:
                return qs.none()
            int_ids = [int(v) for v in scope_value if str(v).isdigit()]
            str_codes = [str(v) for v in scope_value if not str(v).isdigit()]
            return qs.filter(
                Q(id__in=int_ids)
                | Q(code__in=str_codes)
                | Q(config__code__in=str_codes)
                | Q(config__table_code__in=str_codes)
            )

        return qs

    @staticmethod
    def _merge_style_section(existing: dict, updates: dict, overwrite: bool) -> dict:
        """Gộp thuộc tính định dạng mới vào cấu hình hiện có của block."""
        merged = dict(existing or {})
        for key, val in updates.items():
            if overwrite or merged.get(key) is None:
                merged[key] = val
        return merged

    @staticmethod
    def _backup_styles(template, blocks) -> None:
        """Lưu snapshot style_config của các block vào block_layout để hoàn tác."""
        snapshot = {str(b.id): dict(b.style_config or {}) for b in blocks}
        layout = dict(template.block_layout or {})
        layout["bulk_spacing_backup"] = snapshot

        draft_styles = layout.get("block_styles", {})
        for b in blocks:
            draft_styles.pop(b.code, None)
        layout["block_styles"] = draft_styles

        template.block_layout = layout
        template.save(update_fields=["block_layout"])

    @classmethod
    def apply_reset(cls, template, blocks, reset_title: bool, reset_content: bool) -> int:
        """Sao lưu và xóa định dạng tiêu đề hoặc nội dung của các block."""
        if not blocks:
            return 0
        cls._backup_styles(template, blocks)

        updated = 0
        with transaction.atomic():
            for block in blocks:
                cfg = dict(block.style_config or {})
                if reset_title:
                    cfg.pop("title_style", None)
                if reset_content:
                    cfg.pop("content_style", None)
                block.style_config = cfg
                block.save(update_fields=["style_config"])
                updated += 1
        return updated

    @classmethod
    def apply_style(
        cls, template, blocks, title_updates: dict, content_updates: dict, overwrite: bool
    ) -> int:
        """Sao lưu và cập nhật style_config hàng loạt cho danh sách block."""
        if not blocks:
            return 0
        cls._backup_styles(template, blocks)

        updated = 0
        with transaction.atomic():
            for block in blocks:
                cfg = dict(block.style_config or {})
                if title_updates:
                    cfg["title_style"] = cls._merge_style_section(cfg.get("title_style"), title_updates, overwrite)
                if content_updates:
                    cfg["content_style"] = cls._merge_style_section(cfg.get("content_style"), content_updates, overwrite)
                block.style_config = cfg
                block.save(update_fields=["style_config"])
                updated += 1
        return updated
