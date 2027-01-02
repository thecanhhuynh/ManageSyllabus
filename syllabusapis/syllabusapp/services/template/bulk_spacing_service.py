from django.db import transaction
from django.db.models import Q

from syllabuses.models import TemplateBlock


class TemplateBulkSpacingService:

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
        "keep_with_next",
    }
    BULK_TABLE_OPTION_KEYS = {"prevent_row_split", "repeat_table_header"}

    @classmethod
    def parse_payload(cls, data: dict) -> tuple[dict, dict, str | None]:
        if data.get("reset_default"):
            is_reset_title = bool(data.get("reset_title", True))
            is_reset_content = bool(data.get("reset_content", True))
            if not is_reset_title and not is_reset_content:
                return {}, {}, "Vui lòng chọn ít nhất một phần cần khôi phục mặc định."
            return {}, {}, None

        err = cls._validate_style_inputs(data)
        if err:
            return {}, {}, err

        base_spacing = dict(data.get("spacing") or {})
        title_updates = {**base_spacing, **(data.get("title_style") or {})}
        content_updates = {**base_spacing, **(data.get("content_style") or {})}
        is_replace_block_style = bool(data.get("replace_section", False))
        is_apply_title = bool(data.get("apply_title", bool(title_updates)))
        is_apply_content = bool(data.get("apply_content", bool(content_updates)))
        table_options = cls._extract_table_options(data)

        if is_replace_block_style:
            if not is_apply_title and not is_apply_content and not table_options:
                return {}, {}, "Vui lòng chọn ít nhất Tiêu đề hoặc Nội dung."
            return title_updates, content_updates, None

        if not title_updates and not content_updates and not table_options:
            return {}, {}, "Vui lòng chọn ít nhất một thuộc tính định dạng."
        return title_updates, content_updates, None

    @classmethod
    def _extract_table_options(cls, data: dict) -> dict:
        opts = {}
        raw_tbl = data.get("table_options")
        if isinstance(raw_tbl, dict):
            for key in cls.BULK_TABLE_OPTION_KEYS:
                if key in raw_tbl and isinstance(raw_tbl[key], bool):
                    opts[key] = raw_tbl[key]
        for key in cls.BULK_TABLE_OPTION_KEYS:
            if key in data and isinstance(data[key], bool):
                opts[key] = data[key]
        return opts

    @classmethod
    def _validate_style_inputs(cls, data: dict) -> str | None:
        spacing = data.get("spacing")
        if spacing is not None:
            is_valid = isinstance(spacing, dict) and bool(spacing) and set(spacing.keys()).issubset(cls.BULK_SPACING_KEYS)
            if not is_valid:
                return "Thông số khoảng cách không hợp lệ."

        title_raw = data.get("title_style")
        if title_raw is not None and (not isinstance(title_raw, dict) or not set(title_raw.keys()).issubset(cls.BULK_STYLE_KEYS)):
            return "Cấu hình định dạng tiêu đề không hợp lệ."

        content_raw = data.get("content_style")
        if content_raw is not None and (not isinstance(content_raw, dict) or not set(content_raw.keys()).issubset(cls.BULK_STYLE_KEYS)):
            return "Cấu hình định dạng nội dung không hợp lệ."

        raw_tbl = data.get("table_options")
        if raw_tbl is not None and (not isinstance(raw_tbl, dict) or not set(raw_tbl.keys()).issubset(cls.BULK_TABLE_OPTION_KEYS)):
            return "Cấu hình chống tách bảng không hợp lệ."
        return None

    @classmethod
    def execute_bulk(cls, template, data: dict) -> tuple[dict | None, str | None]:
        title_updates, content_updates, err = cls.parse_payload(data)
        if err:
            return None, err

        scope = data.get("scope", "all")
        scope_value = data.get("scope_value")
        is_overwrite = bool(data.get("overwrite", True))
        is_dry_run = bool(data.get("dry_run", False))
        is_reset_default = bool(data.get("reset_default", False))

        blocks = list(cls.get_blocks_for_scope(template, scope, scope_value))
        affected = [
            {"id": b.id, "code": b.code, "name": b.name, "block_type": b.block_type}
            for b in blocks
        ]

        if is_dry_run:
            return {"dry_run": True, "updated_count": len(blocks), "affected_blocks": affected}, None

        if is_reset_default:
            updated_count = cls.apply_reset(
                template,
                blocks,
                bool(data.get("reset_title", True)),
                bool(data.get("reset_content", True)),
            )
        else:
            table_options = cls._extract_table_options(data)
            updated_count = cls.apply_style(
                template,
                blocks,
                title_updates,
                content_updates,
                is_overwrite,
                is_replace_block_style=bool(data.get("replace_section", False)),
                is_apply_title=bool(data.get("apply_title", bool(title_updates))),
                is_apply_content=bool(data.get("apply_content", bool(content_updates))),
                table_options=table_options,
                is_all_scope=(scope == "all"),
            )

        return {
            "dry_run": False,
            "updated_count": updated_count,
            "affected_blocks": affected,
            "can_rollback": updated_count > 0,
        }, None

    @staticmethod
    def get_blocks_for_scope(template, scope: str, scope_value):
        qs = TemplateBlock.objects.filter(template=template, is_active=True)
        if scope == "main_section" and scope_value:
            return qs.filter(sub_section__main_section_id=scope_value)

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
    def _merge_block_style(existing: dict, updates: dict, is_overwrite: bool) -> dict:
        merged = dict(existing or {})
        for key, val in updates.items():
            if is_overwrite or merged.get(key) is None:
                merged[key] = val
        return merged

    @staticmethod
    def _clear_draft_block_styles(template, blocks) -> None:
        layout = dict(template.block_layout or {})
        draft_styles = layout.get("block_styles")
        if not isinstance(draft_styles, dict):
            return
        next_drafts = dict(draft_styles)
        removed = [b.code for b in blocks if next_drafts.pop(b.code, None) is not None]
        if not removed:
            return
        layout["block_styles"] = next_drafts
        template.block_layout = layout
        template.save(update_fields=["block_layout"])

    @classmethod
    def apply_reset(cls, template, blocks, is_reset_title: bool, is_reset_content: bool) -> int:
        if not blocks:
            return 0
        cls._clear_draft_block_styles(template, blocks)

        updated = 0
        with transaction.atomic():
            for block in blocks:
                cfg = dict(block.style_config or {})
                if is_reset_title:
                    cfg.pop("title_style", None)
                if is_reset_content:
                    cfg.pop("content_style", None)
                block.style_config = cfg
                block.save(update_fields=["style_config"])
                updated += 1
        return updated

    @classmethod
    def apply_style(
        cls,
        template,
        blocks,
        title_updates: dict,
        content_updates: dict,
        is_overwrite: bool,
        is_replace_block_style: bool = False,
        is_apply_title: bool | None = None,
        is_apply_content: bool | None = None,
        table_options: dict | None = None,
        is_all_scope: bool = False,
    ) -> int:
        if not blocks:
            return 0
        cls._clear_draft_block_styles(template, blocks)

        should_update_title = bool(title_updates) if is_apply_title is None else is_apply_title
        should_update_content = bool(content_updates) if is_apply_content is None else is_apply_content
        tbl_opts = table_options or {}

        if tbl_opts and is_all_scope:
            layout = dict(template.block_layout or {})
            layout.update(tbl_opts)
            template.block_layout = layout
            template.save(update_fields=["block_layout"])

        updated = 0
        with transaction.atomic():
            for block in blocks:
                update_fields = ["style_config"]
                cfg = dict(block.style_config or {})
                if should_update_title:
                    cfg["title_style"] = (
                        dict(title_updates)
                        if is_replace_block_style
                        else cls._merge_block_style(cfg.get("title_style"), title_updates, is_overwrite)
                    )
                if should_update_content:
                    cfg["content_style"] = (
                        dict(content_updates)
                        if is_replace_block_style
                        else cls._merge_block_style(cfg.get("content_style"), content_updates, is_overwrite)
                    )
                block.style_config = cfg
                if tbl_opts and block.block_type in ("table", "reference"):
                    b_cfg = dict(block.config or {})
                    b_cfg.update(tbl_opts)
                    block.config = b_cfg
                    update_fields.append("config")
                block.save(update_fields=update_fields)
                updated += 1
        return updated
