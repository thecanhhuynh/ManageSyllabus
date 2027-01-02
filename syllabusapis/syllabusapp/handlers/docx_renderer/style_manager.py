import re
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from lxml import etree
from handlers.docx_utils import wtag
from handlers.activity_utils import TEACHING_SESSIONS_CODE
from .xml_helpers import (
    _apply_number_tab_stop,
    _apply_paragraph_style,
    _apply_run_style,
    _apply_table_indent,
    _apply_table_pagination,
    _extract_styles,
    _insert_tab_after_prefix,
    _resolve_indent_pt,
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
            effective["space_after_pt"] = 2
        if "line_spacing" not in effective or effective["line_spacing"] is None:
            effective["line_spacing"] = 1.15

        body = doc._body._element
        prev_children = [el for el in body if el.tag != wtag("sectPr")]
        if prev_children and prev_children[-1].tag == wtag("tbl"):
            effective["space_before_pt"] = max(float(effective["space_before_pt"]), 6)

        p = doc.add_paragraph()
        run = p.add_run(text)
        _apply_paragraph_style(p._p, effective)
        _apply_run_style(run._r, effective)
        num_match = re.match(r"^(\d+[\.\)\-])\s+(.*)$", text or "")
        if num_match:
            _apply_number_tab_stop(p._p)
            _insert_tab_after_prefix(run._r, num_match.group(1), num_match.group(2))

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
                next_el = p._p.getnext()
                if next_el is not None and next_el.tag == wtag("tbl"):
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
        cell_style.pop("indent_left", None)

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
        from handlers.docx_utils import is_matrix_table

        return is_matrix_table(table)

    @staticmethod
    def _apply_default_table_cell_margins(
        table, top_dxa: int = 50, bottom_dxa: int = 50, left_dxa: int = 90, right_dxa: int = 90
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
        cls._ensure_inline_table(table)
        cls._apply_uniform_table_borders(table)
        cls._apply_default_table_cell_margins(table, top_dxa=50, bottom_dxa=50, left_dxa=60, right_dxa=60)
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
        from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
        CLOPLOMatrixSubRenderer._apply_column_widths(table, matrix_column_widths=b_cfg.get("matrix_column_widths"))
        _apply_table_indent(table, b_cfg.get("indent_left"))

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

    @staticmethod
    def _apply_uniform_table_borders(table) -> None:
        tbl = getattr(table, "_tbl", None)
        if tbl is None:
            return
        tbl_pr = tbl.tblPr
        if tbl_pr is None:
            tbl_pr = etree.Element(wtag("tblPr"))
            tbl.insert(0, tbl_pr)
        existing = tbl_pr.find(wtag("tblBorders"))
        if existing is not None:
            tbl_pr.remove(existing)
        attrs = 'w:val="single" w:sz="4" w:space="0" w:color="000000"'
        tbl_pr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                f"<w:top {attrs}/><w:left {attrs}/>"
                f"<w:bottom {attrs}/><w:right {attrs}/>"
                f"<w:insideH {attrs}/><w:insideV {attrs}/>"
                "</w:tblBorders>"
            )
        )
        for tc in tbl.findall(f".//{wtag('tc')}"):
            tc_pr = tc.find(wtag("tcPr"))
            if tc_pr is None:
                continue
            tc_borders = tc_pr.find(wtag("tcBorders"))
            if tc_borders is not None:
                tc_pr.remove(tc_borders)

    @staticmethod
    def _ensure_inline_table(table) -> None:
        tbl_pr = getattr(getattr(table, "_tbl", None), "tblPr", None)
        if tbl_pr is None:
            return
        floating = tbl_pr.find(wtag("tblpPr"))
        if floating is not None:
            tbl_pr.remove(floating)

    @staticmethod
    def _keep_header_with_first_data_row(table, header_row_count: int) -> None:
        if header_row_count <= 0 or len(table.rows) <= header_row_count:
            return
        seen_tcs = set()
        for r_idx in range(header_row_count):
            for cell in table.rows[r_idx].cells:
                if cell._tc in seen_tcs:
                    continue
                seen_tcs.add(cell._tc)
                for para in cell.paragraphs:
                    p_pr = para._p.find(wtag("pPr"))
                    if p_pr is None:
                        p_pr = etree.Element(wtag("pPr"))
                        para._p.insert(0, p_pr)
                    if p_pr.find(wtag("keepNext")) is None:
                        etree.SubElement(p_pr, wtag("keepNext"))

    @staticmethod
    def _adjust_printable_width_for_indent(
        printable_width: int | None,
        indent_pt: float,
        is_landscape: bool | None,
        code: str,
        col_count: int,
    ) -> int | None:
        if indent_pt <= 0:
            return printable_width
        from .table.width_calculator import TableWidthCalculator
        use_landscape = (
            is_landscape
            if is_landscape is not None
            else (code == TEACHING_SESSIONS_CODE or col_count >= 10)
        )
        base_width = printable_width or int(
            TableWidthCalculator.PRINTABLE_LANDSCAPE_TABLE_WIDTH
            if use_landscape
            else TableWidthCalculator.PRINTABLE_TABLE_WIDTH
        )
        indent_emu = int(round(indent_pt * 12700))
        return max(2 * 914400, base_width - indent_emu)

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

        from handlers.docx_utils import is_legend_table

        b_cfg = getattr(block, "config", None) or {}
        indent_pt = _resolve_indent_pt(b_cfg.get("indent_left"))

        if is_legend_table(table):
            from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
            CLOPLOMatrixSubRenderer._format_legend_table(table)
            cls._apply_legend_content_style(table, content_style)
            _apply_table_indent(table, indent_pt)
            return

        named_styles = (block_layout or {}).get("named_styles", {})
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

        cls._ensure_inline_table(table)
        cls._apply_uniform_table_borders(table)
        cls._apply_default_table_cell_margins(table)
        cls._apply_styles_to_table_cells(
            table, header_style, body_style, col_styles, col_keys, is_kv, cell_alignments, table_code=code
        )
        header_cnt = cls._detect_schedule_header_count(table) if code == TEACHING_SESSIONS_CODE else (0 if is_kv else 1)
        prevent_split = cls._resolve_table_bool_flag(block, block_layout, "prevent_row_split", True)
        repeat_hdr = cls._resolve_table_bool_flag(block, block_layout, "repeat_table_header", True)
        _apply_table_pagination(table, header_row_count=header_cnt, prevent_row_split=prevent_split, repeat_table_header=repeat_hdr)
        cls._keep_header_with_first_data_row(table, header_cnt)
        _apply_table_indent(table, indent_pt)

        formula = (block.config or {}).get("column_widths_formula")
        col_count = len(getattr(table, "columns", []) or [])
        effective_printable = cls._adjust_printable_width_for_indent(
            printable_width, indent_pt, is_landscape, code, col_count
        )
        should_fit = bool(
            formula
            or code == TEACHING_SESSIONS_CODE
            or custom_columns
            or col_count >= 8
            or indent_pt > 0
        )
        if should_fit and not is_kv:
            TableManager._apply_column_width(
                table,
                formula=formula,
                table_code=code,
                block_config=block.config,
                is_landscape=is_landscape,
                printable_width=effective_printable,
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
        from handlers.renderers.complex.schedule.schedule_helpers import (
            detect_schedule_header_count,
        )

        return detect_schedule_header_count(table, default=4)

    @staticmethod
    def _collect_col_data_aligns(
        aligns: dict, col_idx: int, header_cnt: int
    ) -> list[tuple[int, str]]:
        suffix = f",{col_idx}"
        entries = []
        for key, val in aligns.items():
            if not val or not isinstance(key, str) or not key.endswith(suffix):
                continue
            row_part = key[: -len(suffix)]
            if not row_part.isdigit():
                continue
            row_num = int(row_part)
            if row_num >= header_cnt:
                entries.append((row_num, val))
        entries.sort(key=lambda item: item[0])
        return entries

    @classmethod
    def _resolve_overflow_col_align(
        cls,
        aligns: dict,
        col_entries: list[tuple[int, str]],
        c: int,
        header_cnt: int,
    ) -> str | None:
        max_row = col_entries[-1][0]
        unique_vals = {val for _, val in col_entries}
        if len(unique_vals) == 1:
            uniform = next(iter(unique_vals))
            if len(col_entries) >= 2:
                return uniform
            if max_row == header_cnt and aligns.get(f"-1,{c}") == uniform:
                return uniform
            return None
        if not aligns.get(f"-1,{c}"):
            return None
        body_vals = [val for row_i, val in col_entries if row_i < max_row]
        if len(body_vals) >= 2 and len(set(body_vals)) == 1:
            return body_vals[0]
        return None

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
        if r == last_r and aligns.get(f"-1,{c}"):
            return aligns.get(f"-1,{c}")
        if r < header_cnt:
            return None
        if aligns.get(f"*,{c}"):
            return aligns.get(f"*,{c}")
        col_entries = cls._collect_col_data_aligns(aligns, c, header_cnt)
        if not col_entries:
            return None
        if is_sched and r < last_r:
            return col_entries[0][1]
        if r <= col_entries[-1][0]:
            return None
        return cls._resolve_overflow_col_align(aligns, col_entries, c, header_cnt)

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
