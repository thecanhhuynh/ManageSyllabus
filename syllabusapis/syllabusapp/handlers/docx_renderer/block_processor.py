import json
import re
from xml.sax.saxutils import escape
from docx import Document
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.shared import Mm
from handlers.renderers.renderer_factory import SubRendererFactory
from handlers.activity_utils import TEACHING_SESSIONS_CODE
from syllabuses.models import Syllabus, TemplateBlock, CustomColumn

from .xml_helpers import (
    _append_xml_to_body,
    _apply_style_to_xml,
    _extract_styles,
    _prepend_position_to_xml,
)
from .style_manager import StyleManager
from .table_manager import TableManager
from .lecturer_manager import LecturerManager
from .credit_manager import CreditManager
from .selection_manager import SelectionManager


class BlockProcessor:

    @staticmethod
    def _fallback_block_custom_columns(block: TemplateBlock, table_code: str) -> list[dict]:
        if not block or not block.template_id or not table_code:
            return []
        return list(
            CustomColumn.objects.filter(
                template_id=block.template_id,
                table_code=table_code,
                is_active=True,
            ).order_by("position", "id").values(
                "column_key", "column_label", "column_type", "default_value", "level"
            )
        )

    @staticmethod
    def _format_sub_heading_text(name: str, position: int | None) -> str:
        if not position or not name:
            return name or ""
        if re.match(r"^\d+[\.\)\-]\s+", name):
            return name
        return f"{position}. {name}"

    @staticmethod
    def _substitute_variables(text: str, data: dict) -> str:
        if not text:
            return ""
        result = text
        if data:
            for key, value in data.items():
                if isinstance(value, (str, int, float)):
                    val_str = escape(str(value))
                    result = result.replace(f"{{{{{key}}}}}", val_str)
                    result = result.replace(f"{{{{{key.lower()}}}}}", val_str)
                    result = result.replace(f"{{{{{key.upper()}}}}}", val_str)
        result = re.sub(r"\{\{[^}]+\}\}", "", result)
        return result

    @staticmethod
    def _apply_label_overrides(text: str, label_overrides: dict) -> str:
        if not text or not label_overrides:
            return text
        result = text
        for group_dict in label_overrides.values():
            if not isinstance(group_dict, dict):
                continue
            for key, label in group_dict.items():
                result = result.replace(f"{{{{LABEL:{key}}}}}", str(label))
        return result



    @classmethod
    def _render_block(
        cls,
        doc: Document,
        block: TemplateBlock,
        data_context: dict,
        block_layout: dict,
        sub_sections_map: dict | None = None,
        custom_columns: list[dict] | None = None,
        object_ids: list[str] | None = None,
        target_table_index: int = 0,
        table_code: str | None = None,
        syllabus: Syllabus | None = None,
        sub_position: int | None = None,
    ) -> None:
        cfg = block.config or {}
        resolved_code = table_code or cfg.get("table_code") or cfg.get("code") or block.code.lower()
        effective_cols = custom_columns if custom_columns is not None else cls._fallback_block_custom_columns(block, resolved_code)

        if block.block_type == "reference":
            cls._render_reference_block(
                doc,
                block,
                data_context,
                sub_sections_map or {},
                block_layout,
                custom_columns=effective_cols,
                object_ids=object_ids,
                target_table_index=target_table_index,
                table_code=resolved_code,
                syllabus=syllabus,
                sub_position=sub_position,
            )
            return

        if block.block_type == "table":
            cls._render_table_block(
                doc,
                block,
                data_context,
                sub_sections_map or {},
                block_layout,
                custom_columns=effective_cols,
                object_ids=object_ids,
                target_table_index=target_table_index,
                table_code=resolved_code,
                syllabus=syllabus,
                sub_position=sub_position,
            )
            return

        if block.block_type == "selection" and SelectionManager.should_use_checkbox(block):
            SelectionManager.render(
                doc, block, data_context, sub_sections_map or {}, block_layout, sub_position=sub_position
            )
            return

        xml_tpl = block.xml_template or ""
        if not xml_tpl.strip():
            return

        label_overrides = block_layout.get("label_overrides", {})
        xml_rendered = cls._apply_label_overrides(xml_tpl, label_overrides)

        named_styles = block_layout.get("named_styles", {}) if isinstance(block_layout, dict) else {}
        fallback_style = named_styles.get("SYLLABUS_BODY") or named_styles.get("Normal") or {}
        title_fallback = named_styles.get("SYLLABUS_HEADING_2") or named_styles.get("Heading2") or {"bold": True}
        title_style, content_style = _extract_styles(block.style_config)

        if cfg.get("indent_left") is not None:
            title_style.setdefault("indent_left", cfg.get("indent_left"))
            content_style.setdefault("indent_left", cfg.get("indent_left"))

        xml_rendered = _apply_style_to_xml(
            xml_snippet=xml_rendered,
            title_style=title_style,
            content_style=content_style,
            fallback_style=fallback_style,
            title_fallback=title_fallback,
        )

        xml_rendered = cls._substitute_variables(xml_rendered, data_context)
        is_unnumbered = str(cfg.get("numbering_mode") or "auto").strip().lower() == "none"
        if sub_position and not is_unnumbered and block.block_type in ("text", "selection"):
            xml_rendered = _prepend_position_to_xml(xml_rendered, sub_position)
        _append_xml_to_body(doc, xml_rendered)

    @classmethod
    def _render_reference_block(
        cls,
        doc: Document,
        block: TemplateBlock,
        data_context: dict,
        sub_sections_map: dict,
        block_layout: dict | None = None,
        custom_columns: list[dict] | None = None,
        object_ids: list[str] | None = None,
        target_table_index: int = 0,
        table_code: str | None = None,
        syllabus: Syllabus | None = None,
        sub_position: int | None = None,
    ) -> None:
        code = (block.config or {}).get("code") or block.code
        resolved_table_code = table_code or (block.config or {}).get("table_code") or code
        raw_sub = sub_sections_map.get(code)
        if not raw_sub:
            ref_data = data_context.get(code)
            sub_section = {"type": "reference", "code": code, "reference_data": ref_data}
        else:
            sub_section = dict(raw_sub)
        sub_section["_block_config"] = dict(block.config or {})

        named_styles = (block_layout or {}).get("named_styles", {})
        title_style, content_style = _extract_styles(block.style_config)

        if content_style:
            for spacing_key in ("space_before_pt", "space_after_pt", "line_spacing"):
                if title_style.get(spacing_key) is None and content_style.get(spacing_key) is not None:
                    title_style[spacing_key] = content_style[spacing_key]

        use_landscape = cls._should_use_landscape(
            block,
            resolved_table_code,
            col_count=cls._estimate_reference_col_count(block, resolved_table_code, custom_columns),
        )
        if use_landscape:
            cls._add_landscape_section(doc)

        if (block.config or {}).get("indent_left") is not None:
            title_style.setdefault("indent_left", (block.config or {}).get("indent_left"))

        heading_text = cls._format_sub_heading_text(
            block.name,
            None if str((block.config or {}).get("numbering_mode") or "auto").lower() == "none" else sub_position,
        )
        StyleManager._render_heading(doc, heading_text, named_styles, title_style)
        cls._render_intro_text(doc, block.config, content_style, named_styles)

        paras_before, tables_before = len(doc.paragraphs), len(doc.tables)
        sub_section["_para_start_idx"] = paras_before
        for renderer in SubRendererFactory.get_renderers(sub_section):
            renderer.render(doc, sub_section, data_context)

        new_paras = doc.paragraphs[paras_before:]
        new_tables = doc.tables[tables_before:]

        label_overrides = (block_layout or {}).get("label_overrides", {})
        if code == "lecturer_info":
            new_paras, new_tables = LecturerManager.render(
                doc, block, sub_section, new_paras, new_tables,
                custom_columns=custom_columns, syllabus=syllabus,
                label_overrides=label_overrides,
            )
        elif code == "credit":
            new_paras, new_tables = CreditManager.render(
                doc, block, sub_section, new_paras, new_tables,
                custom_columns=custom_columns, syllabus=syllabus,
                label_overrides=label_overrides,
            )
        if custom_columns and new_tables:
            TableManager._apply_custom_columns(
                new_tables, custom_columns, block, syllabus,
                object_ids, target_table_index, resolved_table_code,
            )
        target_tables = new_tables
        is_credit_table = str((block.config or {}).get("display_type", "TABLE")).upper() == "TABLE"
        if not target_tables and code == "credit" and target_table_index < len(doc.tables) and is_credit_table:
            target_tables = [doc.tables[target_table_index]]

        if label_overrides and target_tables:
            for tbl in target_tables:
                TableManager._apply_label_overrides_to_table(
                    tbl, resolved_table_code, label_overrides, block_config=block.config
                )

        StyleManager._format_paragraphs(new_paras, content_style, named_styles)
        StyleManager._format_tables(
            target_tables,
            block,
            block_layout,
            content_style,
            custom_columns=custom_columns,
            is_landscape=use_landscape,
            printable_width=cls._get_current_printable_width(doc),
        )

        if use_landscape:
            cls._restore_portrait_section(doc)

    @staticmethod
    def _render_intro_text(
        doc: Document,
        block_config: dict | None,
        content_style: dict | None,
        named_styles: dict,
    ) -> None:
        intro = str((block_config or {}).get("intro_text") or "").strip()
        if not intro:
            return
        p = doc.add_paragraph()
        p.add_run(intro)
        intro_style = {**(content_style or {}), "keep_with_next": True, "space_before_pt": 2, "space_after_pt": 4}
        StyleManager._format_paragraphs([p], intro_style, named_styles)

    @staticmethod
    def _should_use_landscape(
        block: TemplateBlock,
        resolved_code: str,
        col_count: int | None = None,
    ) -> bool:
        orientation = str((block.config or {}).get("page_orientation") or "auto").strip().lower()
        if orientation == "landscape":
            return True
        if orientation == "portrait":
            return False
        if resolved_code == TEACHING_SESSIONS_CODE:
            return True
        return col_count is not None and col_count >= 10

    @staticmethod
    def _estimate_reference_col_count(
        block: TemplateBlock,
        resolved_code: str,
        custom_columns: list[dict] | None = None,
    ) -> int:
        if resolved_code == "credit":
            grid_cols, _ = TableManager._split_credit_custom_columns(custom_columns)
            return 4 + len(grid_cols)
        extra = len(custom_columns or [])
        if resolved_code == TEACHING_SESSIONS_CODE:
            acts = (block.config or {}).get("activity_types")
            act_cnt = len(acts) if isinstance(acts, list) and acts else 3
            return 5 + 2 * act_cnt + extra
        base_map = {
            "assessment_method": 5,
            "assessment_methods": 5,
            "credit": 4,
            "learning_material": 4,
            "course_learning_outcomes": 3,
            "objective_outcomes": 3,
            "requirement_subject": 3,
        }
        return base_map.get(resolved_code, 3) + extra

    @staticmethod
    def _get_current_printable_width(doc: Document) -> int | None:
        if not getattr(doc, "sections", None):
            return None
        sec = doc.sections[-1]
        if not (sec.page_width and sec.left_margin is not None and sec.right_margin is not None):
            return None
        usable = int(sec.page_width) - int(sec.left_margin) - int(sec.right_margin)
        return usable if usable > 0 else None

    @staticmethod
    def _add_landscape_section(doc: Document) -> None:
        sec = doc.add_section(WD_SECTION.NEW_PAGE)
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width = Mm(297)
        sec.page_height = Mm(210)
        sec.left_margin = Mm(20)
        sec.right_margin = Mm(20)
        sec.top_margin = Mm(20)
        sec.bottom_margin = Mm(20)

    @staticmethod
    def _restore_portrait_section(doc: Document) -> None:
        sec = doc.add_section(WD_SECTION.NEW_PAGE)
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.page_width = Mm(210)
        sec.page_height = Mm(297)
        sec.left_margin = Mm(25)
        sec.right_margin = Mm(20)
        sec.top_margin = Mm(20)
        sec.bottom_margin = Mm(20)

    @classmethod
    def _render_table_block(
        cls,
        doc: Document,
        block: TemplateBlock,
        data_context: dict,
        sub_sections_map: dict,
        block_layout: dict | None = None,
        custom_columns: list[dict] | None = None,
        object_ids: list[str] | None = None,
        target_table_index: int = 0,
        table_code: str | None = None,
        syllabus: Syllabus | None = None,
        sub_position: int | None = None,
    ) -> None:
        code = (block.config or {}).get("code") or block.code
        resolved_table_code = table_code or (block.config or {}).get("table_code") or code
        schema = cls._resolve_table_schema(block, resolved_table_code, sub_sections_map, syllabus)
        if not schema:
            if block.xml_template and "<w:tbl" in block.xml_template:
                _append_xml_to_body(doc, block.xml_template)
            return

        named_styles = (block_layout or {}).get("named_styles", {})
        title_style, content_style = _extract_styles(block.style_config)

        if content_style:
            if content_style.get("space_before_pt") is not None and "space_before_pt" not in title_style:
                title_style["space_before_pt"] = content_style["space_before_pt"]
            if content_style.get("space_after_pt") is not None and "space_after_pt" not in title_style:
                title_style["space_after_pt"] = content_style["space_after_pt"]
            if content_style.get("line_spacing") is not None and "line_spacing" not in title_style:
                title_style["line_spacing"] = content_style["line_spacing"]

        raw_cols = schema.get("columns") or []
        has_row_title = bool(
            schema.get("firstColumnHeader")
            or any(isinstance(r, dict) and "rowTitle" in r for r in (schema.get("rows") or []))
        )
        est_cols = len(raw_cols) + (1 if has_row_title else 0) + len(custom_columns or [])
        use_landscape = cls._should_use_landscape(block, resolved_table_code, col_count=est_cols)
        if use_landscape:
            cls._add_landscape_section(doc)

        if (block.config or {}).get("indent_left") is not None:
            title_style.setdefault("indent_left", (block.config or {}).get("indent_left"))

        heading_text = cls._format_sub_heading_text(
            block.name,
            None if str((block.config or {}).get("numbering_mode") or "auto").lower() == "none" else sub_position,
        )
        StyleManager._render_heading(doc, heading_text, named_styles, title_style)
        cls._render_intro_text(doc, block.config, content_style, named_styles)

        label_overrides = (block_layout or {}).get("label_overrides", {})
        table = cls._create_dynamic_table(doc, schema, data_context, label_overrides, resolved_table_code)
        if not table:
            if use_landscape:
                cls._restore_portrait_section(doc)
            return

        if custom_columns:
            TableManager._apply_custom_columns(
                [table], custom_columns, block, syllabus,
                object_ids, 0, resolved_table_code,
            )

        if label_overrides and table:
            TableManager._apply_label_overrides_to_table(table, resolved_table_code, label_overrides)

        StyleManager._format_tables(
            [table],
            block,
            block_layout,
            content_style,
            custom_columns=custom_columns,
            is_landscape=use_landscape,
            printable_width=cls._get_current_printable_width(doc),
        )

        if use_landscape:
            cls._restore_portrait_section(doc)

    @classmethod
    def _resolve_table_schema(
        cls,
        block: TemplateBlock,
        table_code: str,
        sub_sections_map: dict,
        syllabus: Syllabus | None = None,
    ) -> dict | None:
        sub = sub_sections_map.get(table_code)
        if sub and sub.get("table_schema"):
            return sub.get("table_schema")

        if syllabus:
            from syllabuses.models import TableSubSection
            tbl_sub = TableSubSection.objects.filter(
                main_section__syllabus=syllabus,
                code=table_code,
            ).first()
            if tbl_sub and tbl_sub.data:
                return tbl_sub.data if isinstance(tbl_sub.data, dict) else json.loads(tbl_sub.data)

        schema = None
        from syllabuses.models import TemplateTableSubSection
        tpl_sub = TemplateTableSubSection.objects.filter(
            main_section__template_id=block.template_id,
            code=table_code,
        ).first()
        if tpl_sub and tpl_sub.table_schema:
            schema = tpl_sub.table_schema
        elif (block.config or {}).get("table_schema"):
            schema = (block.config or {}).get("table_schema")

        if schema is not None:
            if not syllabus:
                from handlers.sample_data import fill_sample_table_cells
                return fill_sample_table_cells(schema)
            return schema

        if not syllabus and not (block.xml_template and "<w:tbl" in block.xml_template):
            from handlers.sample_data import get_default_sample_table_schema
            return get_default_sample_table_schema()

        return None

    @staticmethod
    def _unwrap_table_overrides(label_overrides: dict | None, table_code: str | None) -> dict:
        if not label_overrides or not table_code:
            return {}
        target = table_code.lower()
        overrides = (
            label_overrides.get(table_code)
            or label_overrides.get(target)
            or label_overrides.get(table_code.upper())
            or {}
        )
        while isinstance(overrides, dict):
            nested = next(
                (v for k, v in overrides.items() if isinstance(k, str) and k.lower() == target and isinstance(v, dict)),
                None,
            )
            if nested is None:
                break
            overrides = nested
        return overrides if isinstance(overrides, dict) else {}

    @classmethod
    def _create_dynamic_table(
        cls,
        doc: Document,
        schema: dict,
        data_context: dict,
        label_overrides: dict | None = None,
        table_code: str | None = None,
    ):
        from handlers.docx_utils import set_cell_bold_text

        raw_columns = list(schema.get("columns", []))
        first_col_header = schema.get("firstColumnHeader")
        rows = schema.get("rows", [])

        columns = []
        if first_col_header or any("rowTitle" in r for r in rows if isinstance(r, dict)):
            columns.append({"field": "rowTitle", "headerName": first_col_header or "Tiêu đề hàng"})
        columns.extend(raw_columns)

        if not columns:
            return None

        if not rows:
            rows = [{col.get("field") or col.get("id"): "" for col in columns}]

        table = doc.add_table(rows=len(rows) + 1, cols=len(columns))
        table.style = "Table Grid"
        tbl_overrides = cls._unwrap_table_overrides(label_overrides, table_code)

        for c_idx, col in enumerate(columns):
            f_name = col.get("field") or col.get("id") or f"c_{c_idx + 1}"
            override_val = tbl_overrides.get(f_name) or tbl_overrides.get(f"col_{c_idx}")
            h_text = str(override_val or col.get("headerName") or col.get("name") or f"Cột {c_idx + 1}")
            set_cell_bold_text(table.rows[0].cells[c_idx], h_text)

        for r_idx, row_data in enumerate(rows):
            row_cells = table.rows[r_idx + 1].cells
            for c_idx, col in enumerate(columns):
                f_name = col.get("field") or col.get("id") or f"c_{c_idx + 1}"
                val = row_data.get(f_name, "")
                row_cells[c_idx].text = str(val) if val is not None else ""

        return table
