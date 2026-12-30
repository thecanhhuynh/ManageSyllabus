from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from lxml import etree
from handlers.docx_utils import wtag
from handlers.activity_utils import TEACHING_SESSIONS_CODE
from .xml_helpers import (
    _apply_paragraph_style,
    _apply_run_style,
    _apply_table_inner_h_border,
    _apply_table_pagination,
    _extract_styles,
)
from .table_manager import TableManager


class StyleManager:

    @staticmethod
    def _render_heading(doc: Document, text: str, named_styles: dict, title_style: dict) -> None:
        fallback = named_styles.get("SYLLABUS_HEADING_2") or {}
        effective = dict(fallback)
        effective.update({k: v for k, v in title_style.items() if v is not None})
        if "bold" not in effective:
            effective["bold"] = True
        if "keep_with_next" not in effective:
            effective["keep_with_next"] = True

        if "space_before_pt" not in effective or effective["space_before_pt"] is None:
            effective["space_before_pt"] = 4
        if "space_after_pt" not in effective or effective["space_after_pt"] is None:
            effective["space_after_pt"] = 4

        p = doc.add_paragraph()
        run = p.add_run(text)
        _apply_paragraph_style(p._p, effective)
        _apply_run_style(run._r, effective)

    @classmethod
    def _format_paragraphs(cls, paragraphs: list, content_style: dict | None, named_styles: dict) -> None:
        if not paragraphs:
            return
        fallback = named_styles.get("SYLLABUS_BODY") or {}
        effective = dict(fallback)
        for k, v in (content_style or {}).items():
            if v is not None:
                effective[k] = v
                
        for p in paragraphs:
            if not p.text.strip():
                empty_style = dict(effective)
                empty_style["space_before_pt"] = 0
                empty_style["line_spacing"] = 1.0
                _apply_paragraph_style(p._p, empty_style)
            else:
                p_style = dict(effective)
                if "ma trận tích hợp" in p.text.lower():
                    p_style["alignment"] = "CENTER"
                    p_style.setdefault("keep_with_next", True)
                _apply_paragraph_style(p._p, p_style)
                
            is_bullet_heading = p.text.strip().startswith("•")
            explicit_bold = (content_style or {}).get("bold")
            explicit_italic = (content_style or {}).get("italic")
            for idx, r in enumerate(p.runs):
                run_style = dict(effective)
                if explicit_bold is None:
                    if (is_bullet_heading and idx == 0) or r.bold:
                        run_style["bold"] = True
                elif explicit_bold is False and not r.bold:
                    run_style["bold"] = False
                if r.italic and not explicit_italic:
                    run_style["italic"] = True
                _apply_run_style(r._r, run_style)

    @staticmethod
    def _get_effective_cell_style(base_style: dict, col_style: dict | None) -> dict:
        if not col_style:
            return base_style
        effective = dict(base_style)
        for k, v in col_style.items():
            if k == "align" and "alignment" not in col_style:
                effective["alignment"] = str(v).lower()
            elif v is not None:
                effective[k] = v
        return effective

    @staticmethod
    def _format_cell(cell, style: dict, preserve_run_bold: bool = False) -> None:
        if not cell or not style:
            return

        cell_style = dict(style)

        cell_style["space_before_pt"] = 0
        cell_style["space_after_pt"] = 0

        if not cell_style.get("line_spacing"):
            cell_style["line_spacing"] = 1.15

        align = str(cell_style.get("alignment") or "").lower()
        v_align = str(cell_style.get("vertical_alignment") or "").lower()
        if v_align == "top":
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        elif v_align == "bottom":
            cell.vertical_alignment = WD_ALIGN_VERTICAL.BOTTOM
        elif v_align == "center" or align == "center":
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

        for para in cell.paragraphs:
            _apply_paragraph_style(para._p, cell_style)
            for run in para.runs:
                run_style = dict(cell_style, bold=True) if (preserve_run_bold and run.bold) else cell_style
                _apply_run_style(run._r, run_style)

    @staticmethod
    def _is_matrix_table(table) -> bool:
        if not getattr(table, "rows", None) or not table.rows:
            return False
        cells = [c.text.strip().lower() for c in table.rows[0].cells]
        return len(cells) > 1 and "clos" in cells[0] and any("plo" in c for c in cells[1:])

    @staticmethod
    def _apply_default_table_cell_margins(
        table, top_dxa: int = 90, bottom_dxa: int = 90, left_dxa: int = 120, right_dxa: int = 120
    ) -> None:
        tbl_pr = getattr(getattr(table, "_tbl", None), "tblPr", None)
        if tbl_pr is None:
            return
        cell_mar = tbl_pr.find(wtag("tblCellMar"))
        if cell_mar is None:
            cell_mar = etree.SubElement(tbl_pr, wtag("tblCellMar"))
        cell_mar.clear()
        for side, val in (("top", top_dxa), ("bottom", bottom_dxa), ("left", left_dxa), ("right", right_dxa)):
            el = etree.SubElement(cell_mar, wtag(side))
            el.set(wtag("w"), str(val))
            el.set(wtag("type"), "dxa")

    @staticmethod
    def _resolve_table_bool_flag(block, block_layout: dict | None, key: str, default: bool = True) -> bool:
        b_cfg = getattr(block, "config", None) or {}
        if key in b_cfg and isinstance(b_cfg[key], bool):
            return b_cfg[key]
        if isinstance(block_layout, dict) and key in block_layout and isinstance(block_layout[key], bool):
            return block_layout[key]
        return default

    @classmethod
    def _format_matrix_table(
        cls,
        table,
        header_style: dict,
        body_style: dict,
        block=None,
        block_layout: dict | None = None,
    ) -> None:
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cls._apply_default_table_cell_margins(table, top_dxa=60, bottom_dxa=60, left_dxa=60, right_dxa=60)
        for row_idx, row in enumerate(table.rows):
            is_header = row_idx == 0
            base = header_style if is_header else body_style
            for col_idx, cell in enumerate(row.cells):
                effective = cls._get_effective_cell_style(base, None)
                effective = dict(effective, alignment="CENTER", vertical_alignment="center")
                if is_header or col_idx == 0:
                    effective = dict(effective, bold=True)
                cls._format_cell(cell, effective)
        b_cfg = getattr(block, "config", None) or {}
        prevent_split = cls._resolve_table_bool_flag(block, block_layout, "prevent_row_split", True)
        repeat_hdr = cls._resolve_table_bool_flag(block, block_layout, "repeat_table_header", True)
        _apply_table_pagination(table, header_row_count=1, prevent_row_split=prevent_split, repeat_table_header=repeat_hdr)
        _apply_table_inner_h_border(table, b_cfg.get("inner_h_border_style"))
        from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
        CLOPLOMatrixSubRenderer._apply_column_widths(table, matrix_column_widths=b_cfg.get("matrix_column_widths"))

    @staticmethod
    def _apply_legend_content_style(table, content_style: dict | None) -> None:
        if not content_style:
            return
        legend_style = {
            k: v for k, v in content_style.items()
            if k in ("font_name", "font_size_pt", "color") and v is not None
        }
        if not legend_style:
            return
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        _apply_run_style(run._r, legend_style)

    @classmethod
    def _format_single_table(
        cls,
        table,
        block,
        block_layout: dict | None,
        content_style: dict | None = None,
        custom_columns: list[dict] | None = None,
        is_landscape: bool | None = None,
        printable_width: int | None = None,
    ) -> None:
        if not table or not getattr(table, "rows", None):
            return

        if content_style is None:
            _, content_style = _extract_styles(block.style_config)

        if table.rows and "không đáp ứng" in (table.rows[0].cells[0].text or "").lower():
            from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
            CLOPLOMatrixSubRenderer._format_legend_table(table)
            cls._apply_legend_content_style(table, content_style)
            return

        named_styles = (block_layout or {}).get("named_styles", {})
        b_cfg = getattr(block, "config", None) or {}
        header_style = dict(named_styles.get("SYLLABUS_TABLE_HEADER", {}))
        for k in ("font_name", "font_size_pt", "color", "line_spacing", "italic", "underline"):
            if content_style.get(k) is not None:
                header_style[k] = content_style[k]
        header_style.setdefault("bold", True)
        header_style.setdefault("alignment", "CENTER")
        if isinstance(b_cfg.get("table_header_bold"), bool):
            header_style["bold"] = b_cfg["table_header_bold"]

        body_style = dict(named_styles.get("SYLLABUS_TABLE_BODY", {}))
        body_style.update({k: v for k, v in content_style.items() if v is not None})

        if cls._is_matrix_table(table):
            cls._format_matrix_table(table, header_style, body_style, block=block, block_layout=block_layout)
            return

        code = b_cfg.get("code") or block.code
        col_styles = {**(block_layout or {}).get("column_styles", {}).get(code, {}), **b_cfg.get("column_styles", {})}
        cell_alignments = b_cfg.get("cell_alignments", {})
        col_keys = TableManager._resolve_column_keys(table, code, custom_columns=custom_columns)
        is_kv = TableManager._is_key_value_table(table)

        cls._apply_default_table_cell_margins(table)
        cls._apply_styles_to_table_cells(
            table, header_style, body_style, col_styles, col_keys, is_kv, cell_alignments, table_code=code
        )
        header_cnt = cls._detect_schedule_header_count(table) if code == TEACHING_SESSIONS_CODE else (0 if is_kv else 1)
        prevent_split = cls._resolve_table_bool_flag(block, block_layout, "prevent_row_split", True)
        repeat_hdr = cls._resolve_table_bool_flag(block, block_layout, "repeat_table_header", True)
        _apply_table_pagination(table, header_row_count=header_cnt, prevent_row_split=prevent_split, repeat_table_header=repeat_hdr)
        _apply_table_inner_h_border(table, b_cfg.get("inner_h_border_style"))

        formula = (block.config or {}).get("column_widths_formula")
        col_count = len(getattr(table, "columns", []) or [])
        should_fit = bool(
            formula
            or code == TEACHING_SESSIONS_CODE
            or custom_columns
            or col_count >= 8
        )
        if should_fit and not is_kv:
            TableManager._apply_column_width(
                table,
                formula=formula,
                table_code=code,
                block_config=block.config,
                is_landscape=is_landscape,
                printable_width=printable_width,
            )

    @classmethod
    def _format_cell_at(
        cls,
        cell,
        base: dict,
        col_style: dict | None,
        align: str | None,
        is_header: bool,
        is_kv_key: bool,
        preserve_run_bold: bool = False,
    ) -> None:
        effective = cls._get_effective_cell_style(base, col_style)
        if align:
            effective = dict(effective, alignment=str(align).upper())
        if is_header:
            effective = dict(effective, vertical_alignment="center")
        if is_kv_key:
            effective = dict(effective, bold=True)
        cls._format_cell(cell, effective, preserve_run_bold=preserve_run_bold)

    @staticmethod
    def _detect_schedule_header_count(table) -> int:
        for idx, row in enumerate(table.rows):
            text = row.cells[0].text.strip() if row.cells else ""
            if "(1)" in text:
                return idx + 1
        return 4

    @classmethod
    def _resolve_cell_align(
        cls,
        aligns: dict,
        r: int,
        c: int,
        last_r: int,
        is_sched: bool,
        header_cnt: int,
    ) -> str | None:
        if not aligns:
            return None
        direct = aligns.get(f"{r},{c}")
        if direct:
            return direct
        if r == last_r:
            return aligns.get(f"-1,{c}")
        if not (is_sched and header_cnt <= r < last_r):
            return None
        for i in range(header_cnt, last_r + 1):
            val = aligns.get(f"{i},{c}")
            if val:
                return val
        return None

    @classmethod
    def _apply_styles_to_table_cells(
        cls,
        table,
        header_style: dict,
        body_style: dict,
        col_styles: dict,
        col_keys: list,
        is_kv: bool,
        cell_alignments: dict,
        table_code: str = "",
    ) -> None:
        formatted_tcs = set()
        last_row_idx = len(table.rows) - 1
        is_sched = table_code == TEACHING_SESSIONS_CODE
        header_cnt = cls._detect_schedule_header_count(table) if is_sched else 1

        for row_idx, row in enumerate(table.rows):
            is_header = (row_idx < header_cnt) if is_sched else (row_idx == 0 and not is_kv)
            base = header_style if is_header else body_style
            for col_idx, cell in enumerate(row.cells):
                if cell._tc in formatted_tcs:
                    continue
                formatted_tcs.add(cell._tc)
                col_key = col_keys[col_idx] if col_idx < len(col_keys) else str(col_idx)
                col_style = col_styles.get(col_key) or col_styles.get(str(col_idx))
                align = cls._resolve_cell_align(
                    cell_alignments, row_idx, col_idx, last_row_idx, is_sched, header_cnt
                )
                cls._format_cell_at(
                    cell,
                    base,
                    col_style,
                    align,
                    is_header,
                    is_kv and col_idx == 0,
                    preserve_run_bold=(table_code == "credit" and row_idx >= 2),
                )

    @classmethod
    def _format_tables(
        cls,
        tables: list,
        block,
        block_layout: dict | None,
        content_style: dict | None = None,
        custom_columns: list[dict] | None = None,
        is_landscape: bool | None = None,
        printable_width: int | None = None,
    ) -> None:
        if not tables:
            return
        if content_style is None:
            _, content_style = _extract_styles(block.style_config)
        for table in tables:
            cls._format_single_table(
                table,
                block,
                block_layout,
                content_style,
                custom_columns=custom_columns,
                is_landscape=is_landscape,
                printable_width=printable_width,
            )
