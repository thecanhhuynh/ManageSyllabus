import math
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from lxml import etree

from handlers.docx_utils import wtag

from .style_manager import StyleManager
from .table.width_calculator import TableWidthCalculator
from .xml_helpers import (
    _apply_number_tab_stop,
    _apply_paragraph_style,
    _apply_run_style,
    _apply_table_indent,
    _apply_table_pagination,
    _extract_styles,
    _resolve_indent_pt,
)

CHECKBOX_DISPLAY_TYPES = {"CHECKBOX_HORIZONTAL", "CHECKBOX_GRID_2COL"}
DEFAULT_CHECKED_SYMBOL = "x"
DEFAULT_UNCHECKED_SYMBOL = "☐"
DEFAULT_CHECKBOX_GAP_PT = 27.0
PRINTABLE_CHECKBOX_DXA = 9331
COLOR_EMOJI_CHECK_SYMBOLS = {"✅", "☑️"}
MONO_SYMBOL_GLYPHS = {"☑", "☒", "✓", "✔", "☐", "□"}


class SelectionManager:

    @staticmethod
    def should_use_checkbox(block) -> bool:
        if not block or getattr(block, "block_type", None) != "selection":
            return False
        disp = str((block.config or {}).get("display_type") or "INLINE_TEXT").strip().upper()
        return disp in CHECKBOX_DISPLAY_TYPES

    @staticmethod
    def normalize_symbol_pair(checked_sym: str | None, unchecked_sym: str | None) -> tuple[str, str]:
        checked = str(checked_sym or "").strip() or DEFAULT_CHECKED_SYMBOL
        unchecked = str(unchecked_sym or "").strip() or DEFAULT_UNCHECKED_SYMBOL
        if checked in COLOR_EMOJI_CHECK_SYMBOLS:
            checked = DEFAULT_CHECKED_SYMBOL
        if unchecked in COLOR_EMOJI_CHECK_SYMBOLS:
            unchecked = DEFAULT_UNCHECKED_SYMBOL
        return checked, unchecked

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
        effective_content = {
            **body_fallback,
            **{k: v for k, v in content_style.items() if v is not None},
            "alignment": content_style.get("alignment") or "LEFT",
        }
        indent_pt = _resolve_indent_pt(cfg.get("indent_left"))
        if indent_pt > 0:
            title_style["indent_left"] = indent_pt

        is_unnumbered = str(cfg.get("numbering_mode") or "auto").strip().lower() == "none"
        effective_pos = None if is_unnumbered else sub_position
        heading = cls._format_heading(block.name, effective_pos)
        StyleManager._render_heading(doc, heading, named_styles, title_style)

        options, selected_norm = cls._resolve_options(block, sub_sections_map, data_context)
        if not options:
            return

        checked_sym, unchecked_sym = cls.normalize_symbol_pair(
            cfg.get("checked_symbol"), cfg.get("unchecked_symbol")
        )
        gap_pt = cls._resolve_checkbox_gap_pt(cfg.get("checkbox_gap_pt"))
        disp = str(cfg.get("display_type") or "CHECKBOX_HORIZONTAL").strip().upper()

        if disp == "CHECKBOX_GRID_2COL":
            cls._render_grid_2col(
                doc, options, selected_norm, checked_sym, unchecked_sym,
                effective_content, gap_pt=gap_pt, indent_pt=indent_pt,
            )
            return
        cls._render_horizontal(
            doc, options, selected_norm, checked_sym, unchecked_sym,
            effective_content, gap_pt=gap_pt, indent_pt=indent_pt,
        )

    @staticmethod
    def _resolve_checkbox_gap_pt(raw_gap) -> float:
        if raw_gap is None:
            return DEFAULT_CHECKBOX_GAP_PT
        try:
            val = float(raw_gap)
            return max(8.0, min(72.0, val))
        except (TypeError, ValueError):
            return DEFAULT_CHECKBOX_GAP_PT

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
    def _clear_table_and_cell_borders(table) -> None:
        tbl_pr = table._tbl.tblPr
        if tbl_pr is not None:
            existing = tbl_pr.find(wtag("tblBorders"))
            if existing is not None:
                tbl_pr.remove(existing)
            tbl_pr.append(
                parse_xml(
                    f'<w:tblBorders {nsdecls("w")}>'
                    '<w:top w:val="nil"/><w:left w:val="nil"/>'
                    '<w:bottom w:val="nil"/><w:right w:val="nil"/>'
                    '<w:insideH w:val="nil"/><w:insideV w:val="nil"/>'
                    "</w:tblBorders>"
                )
            )
            cell_mar = tbl_pr.find(wtag("tblCellMar"))
            if cell_mar is None:
                cell_mar = etree.SubElement(tbl_pr, wtag("tblCellMar"))
            cell_mar.clear()
            for side, val in (("top", 25), ("bottom", 25), ("left", 0), ("right", 80)):
                el = etree.SubElement(cell_mar, wtag(side))
                el.set(wtag("w"), str(val))
                el.set(wtag("type"), "dxa")

    @staticmethod
    def _clear_cell_borders(cell) -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        existing = tc_pr.find(wtag("tcBorders"))
        if existing is not None:
            tc_pr.remove(existing)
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
        cls, cell, text: str, sym: str, content_style: dict, col_dxa: int, gap_pt: float = DEFAULT_CHECKBOX_GAP_PT
    ) -> None:
        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cls._clear_cell_borders(cell)
        tc_pr = cell._tc.get_or_add_tcPr()
        tc_w = tc_pr.find(wtag("tcW"))
        if tc_w is None:
            tc_w = etree.SubElement(tc_pr, wtag("tcW"))
        tc_w.set(wtag("w"), str(col_dxa))
        tc_w.set(wtag("type"), "dxa")

        gap_dxa = max(160, min(int(round(gap_pt * 20)), max(col_dxa // 2, 160)))
        p = cell.paragraphs[0]
        sym_run = p.add_run(sym)
        etree.SubElement(sym_run._r, wtag("tab"))
        text_run = p.add_run(text)
        cell_style = {
            "alignment": "LEFT",
            "color": "000000",
            "space_before_pt": 1,
            "space_after_pt": 2,
            "line_spacing": 1.15,
            **{k: v for k, v in (content_style or {}).items() if v is not None},
        }
        sym_style = {
            **cell_style,
            "bold": False,
            "italic": False,
            "underline": False,
        }
        if sym in MONO_SYMBOL_GLYPHS:
            sym_style["font_name"] = "DejaVu Sans"
        _apply_paragraph_style(p._p, cell_style)
        _apply_number_tab_stop(p._p, tab_pos_dxa=gap_dxa)
        p_pr = p._p.find(wtag("pPr"))
        ind = p_pr.find(wtag("ind"))
        if ind is None:
            ind = etree.SubElement(p_pr, wtag("ind"))
        ind.set(wtag("left"), str(gap_dxa))
        ind.set(wtag("hanging"), str(gap_dxa))
        _apply_run_style(sym_run._r, sym_style)
        _apply_run_style(text_run._r, cell_style)

    @classmethod
    def _render_checkbox_table(
        cls,
        doc: Document,
        options: list[str],
        selected_norm: set[str],
        checked_sym: str,
        unchecked_sym: str,
        content_style: dict,
        col_count: int,
        column_major: bool = False,
        gap_pt: float = DEFAULT_CHECKBOX_GAP_PT,
        indent_pt: float = 0.0,
    ) -> None:
        row_count = math.ceil(len(options) / col_count)
        tbl = doc.add_table(rows=row_count, cols=col_count)
        tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
        tbl.autofit = False

        indent_dxa = _apply_table_indent(tbl, indent_pt)
        available_dxa = max(2880, PRINTABLE_CHECKBOX_DXA - indent_dxa)
        base_dxa = available_dxa // col_count
        dxa_widths = [base_dxa] * col_count
        dxa_widths[-1] += available_dxa - sum(dxa_widths)
        TableWidthCalculator.set_table_grid_and_width(tbl, dxa_widths)
        cls._clear_table_and_cell_borders(tbl)
        _apply_table_pagination(tbl, header_row_count=0, prevent_row_split=True, repeat_table_header=False)

        for r_idx in range(row_count):
            for c_idx in range(col_count):
                opt_idx = (r_idx + c_idx * row_count) if column_major else (r_idx * col_count + c_idx)
                cell = tbl.rows[r_idx].cells[c_idx]
                if opt_idx >= len(options):
                    cls._clear_cell_borders(cell)
                    tc_pr = cell._tc.get_or_add_tcPr()
                    tc_w = tc_pr.find(wtag("tcW"))
                    if tc_w is None:
                        tc_w = etree.SubElement(tc_pr, wtag("tcW"))
                    tc_w.set(wtag("w"), str(dxa_widths[c_idx]))
                    tc_w.set(wtag("type"), "dxa")
                    continue
                opt = options[opt_idx]
                sym = checked_sym if opt.strip().lower() in selected_norm else unchecked_sym
                cls._populate_option_cell(cell, opt, sym, content_style, dxa_widths[c_idx], gap_pt=gap_pt)

    @classmethod
    def _render_horizontal(
        cls,
        doc: Document,
        options: list[str],
        selected_norm: set[str],
        checked_sym: str,
        unchecked_sym: str,
        content_style: dict,
        gap_pt: float = DEFAULT_CHECKBOX_GAP_PT,
        indent_pt: float = 0.0,
    ) -> None:
        col_count = min(max(len(options), 1), 4)
        cls._render_checkbox_table(
            doc, options, selected_norm, checked_sym, unchecked_sym,
            content_style, col_count=col_count, column_major=False, gap_pt=gap_pt, indent_pt=indent_pt,
        )

    @classmethod
    def _render_grid_2col(
        cls,
        doc: Document,
        options: list[str],
        selected_norm: set[str],
        checked_sym: str,
        unchecked_sym: str,
        content_style: dict,
        gap_pt: float = DEFAULT_CHECKBOX_GAP_PT,
        indent_pt: float = 0.0,
    ) -> None:
        cls._render_checkbox_table(
            doc, options, selected_norm, checked_sym, unchecked_sym,
            content_style, col_count=2, column_major=True, gap_pt=gap_pt, indent_pt=indent_pt,
        )
