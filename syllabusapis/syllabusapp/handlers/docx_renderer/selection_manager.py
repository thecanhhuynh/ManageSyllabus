import math
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches

from .style_manager import StyleManager
from .xml_helpers import _apply_paragraph_style, _apply_run_style, _extract_styles

CHECKBOX_DISPLAY_TYPES = {"CHECKBOX_HORIZONTAL", "CHECKBOX_GRID_2COL"}


class SelectionManager:

    @staticmethod
    def should_use_checkbox(block) -> bool:
        if not block or getattr(block, "block_type", None) != "selection":
            return False
        disp = str((block.config or {}).get("display_type") or "INLINE_TEXT").strip().upper()
        return disp in CHECKBOX_DISPLAY_TYPES

    @classmethod
    def render(
        cls,
        doc: Document,
        block,
        data_context: dict,
        sub_sections_map: dict,
        block_layout: dict | None,
        sub_position: int | None = None,
    ) -> None:
        cfg = block.config or {}
        named_styles = (block_layout or {}).get("named_styles", {}) if isinstance(block_layout, dict) else {}
        title_style, content_style = _extract_styles(block.style_config)
        body_fallback = named_styles.get("SYLLABUS_BODY") or {}
        effective_content = {**body_fallback, **{k: v for k, v in content_style.items() if v is not None}}
        if cfg.get("indent_left") is not None:
            title_style.setdefault("indent_left", cfg.get("indent_left"))

        is_unnumbered = str(cfg.get("numbering_mode") or "auto").strip().lower() == "none"
        effective_pos = None if is_unnumbered else sub_position
        heading = cls._format_heading(block.name, effective_pos)
        StyleManager._render_heading(doc, heading, named_styles, title_style)

        options, selected_norm = cls._resolve_options(block, sub_sections_map, data_context)
        if not options:
            return

        checked_sym = str(cfg.get("checked_symbol") or "X")
        unchecked_sym = str(cfg.get("unchecked_symbol") or "☐")
        disp = str(cfg.get("display_type") or "CHECKBOX_HORIZONTAL").strip().upper()

        if disp == "CHECKBOX_GRID_2COL":
            cls._render_grid_2col(doc, options, selected_norm, checked_sym, unchecked_sym, effective_content)
            return
        cls._render_horizontal(doc, options, selected_norm, checked_sym, unchecked_sym, effective_content)

    @staticmethod
    def _format_heading(name: str, sub_position: int | None) -> str:
        clean = (name or "").strip().rstrip(":").strip()
        prefix = f"{sub_position}. " if sub_position else ""
        return f"{prefix}{clean}:" if clean else ""

    @classmethod
    def _resolve_options(
        cls, block, sub_sections_map: dict, data_context: dict
    ) -> tuple[list[str], set[str]]:
        cfg = block.config or {}
        code = cfg.get("code") or block.code
        sub = sub_sections_map.get(code) or {}
        selected = cls._extract_selected_names(sub, data_context, code)
        selected_norm = {s.strip().lower() for s in selected if s and s.strip()}

        all_options = cls._load_group_options(block, sub, cfg)
        if not all_options:
            all_options = list(selected)
        return all_options, selected_norm

    @staticmethod
    def _extract_selected_names(sub: dict, data_context: dict, code: str) -> list[str]:
        sel_vals = sub.get("selected_values") or []
        names = [
            str(item.get("name_value") or "").strip()
            for item in sel_vals
            if isinstance(item, dict) and str(item.get("name_value") or "").strip()
        ]
        if names:
            return names
        list_key = f"{str(code).upper()}_LIST"
        if isinstance(data_context.get(list_key), list):
            return [str(v).strip() for v in data_context[list_key] if str(v).strip()]
        raw = data_context.get(str(code).upper()) or data_context.get(str(code).lower()) or ""
        if isinstance(raw, str) and raw.strip():
            return [part.strip() for part in raw.split(",") if part.strip()]
        return []

    @staticmethod
    def _load_group_options(block, sub: dict, cfg: dict) -> list[str]:
        group_id = cfg.get("attribute_group_id") or sub.get("attribute_group_id")
        if not group_id and getattr(block, "sub_section_id", None):
            try:
                from syllabuses.models import TemplateSelectionSubSection
                tpl_sub = TemplateSelectionSubSection.objects.filter(id=block.sub_section_id).first()
                if tpl_sub:
                    group_id = tpl_sub.attribute_group_id
            except Exception:
                group_id = None
        if not group_id:
            return []
        try:
            from syllabuses.models import AttributeValue
            return [
                n.strip()
                for n in AttributeValue.objects.filter(attribute_group_id=group_id)
                .order_by("id")
                .values_list("name_value", flat=True)
                if n and n.strip()
            ]
        except Exception:
            return []

    @staticmethod
    def _clear_cell_borders(cell) -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        tc_pr.append(
            parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                '<w:top w:val="nil"/><w:left w:val="nil"/>'
                '<w:bottom w:val="nil"/><w:right w:val="nil"/>'
                "</w:tcBorders>"
            )
        )

    @classmethod
    def _populate_option_cell(
        cls, cell, text: str, sym: str, content_style: dict, col_width
    ) -> None:
        cell.width = col_width
        cls._clear_cell_borders(cell)
        p = cell.paragraphs[0]
        run = p.add_run(f"{sym}   {text}")
        cell_style = {**content_style, "alignment": "LEFT", "space_before_pt": 1, "space_after_pt": 2}
        _apply_paragraph_style(p._p, cell_style)
        _apply_run_style(run._r, cell_style)

    @classmethod
    def _render_horizontal(
        cls,
        doc: Document,
        options: list[str],
        selected_norm: set[str],
        checked_sym: str,
        unchecked_sym: str,
        content_style: dict,
    ) -> None:
        if len(options) <= 4:
            tbl = doc.add_table(rows=1, cols=len(options))
            tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
            tbl.autofit = False
            col_w = Inches(6.48 / len(options))
            for idx, opt in enumerate(options):
                sym = checked_sym if opt.strip().lower() in selected_norm else unchecked_sym
                cls._populate_option_cell(tbl.rows[0].cells[idx], opt, sym, content_style, col_w)
            return

        p = doc.add_paragraph()
        parts = [
            f"{checked_sym if opt.strip().lower() in selected_norm else unchecked_sym}  {opt}"
            for opt in options
        ]
        run = p.add_run("     ".join(parts))
        p_style = {**content_style, "alignment": "LEFT", "indent_left": 18}
        _apply_paragraph_style(p._p, p_style)
        _apply_run_style(run._r, p_style)

    @classmethod
    def _render_grid_2col(
        cls,
        doc: Document,
        options: list[str],
        selected_norm: set[str],
        checked_sym: str,
        unchecked_sym: str,
        content_style: dict,
    ) -> None:
        row_count = math.ceil(len(options) / 2)
        tbl = doc.add_table(rows=row_count, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
        tbl.autofit = False
        col_w = Inches(3.24)

        for r_idx in range(row_count):
            for c_idx in range(2):
                opt_idx = r_idx + c_idx * row_count
                cell = tbl.rows[r_idx].cells[c_idx]
                if opt_idx >= len(options):
                    cell.width = col_w
                    cls._clear_cell_borders(cell)
                    continue
                opt = options[opt_idx]
                sym = checked_sym if opt.strip().lower() in selected_norm else unchecked_sym
                cls._populate_option_cell(cell, opt, sym, content_style, col_w)
