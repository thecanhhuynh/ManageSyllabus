import re
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from handlers.docx_utils import (
    ReferenceCode,
    clear_table_data_rows,
    get_or_add_xml,
    is_legend_table,
    is_matrix_table,
    wtag,
)
from handlers.renderers.base_sub_renderer import BaseSubRenderer


class CLOPLOMatrixSubRenderer(BaseSubRenderer):

    def can_render(self, sub_section: dict) -> bool:
        if not isinstance(sub_section, dict):
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code == ReferenceCode.COURSE_LEARNING_OUTCOMES

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, list):
            return

        self._ensure_matrix_title(doc)
        table = self._find_matrix_table(doc)
        if not table:
            table = self._create_matrix_table(doc, ref_data)

        self._render_matrix(table, ref_data)
        self._ensure_matrix_legend(doc)

    @staticmethod
    def _ensure_matrix_title(doc: Document):
        title_text = "Ma trận tích hợp giữa chuẩn đầu ra của môn học và chuẩn đầu ra của chương trình đào tạo"
        for p in doc.paragraphs:
            if "ma trận tích hợp" in p.text.lower():
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                return p
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        run = p.add_run(title_text)
        run.font.name = "Times New Roman"
        return p

    @staticmethod
    def _collect_sorted_plo_ids(groups: list) -> list:
        plo_ids = {
            p["plo_id"]
            for g in groups
            for c in (g.get("clos") or [])
            for p in (c.get("plos") or [])
            if p.get("plo_id") is not None
        }
        return sorted(plo_ids) or [1, 2, 3]

    @classmethod
    def _create_matrix_table(cls, doc: Document, groups: list):
        sorted_plos = cls._collect_sorted_plo_ids(groups)
        table = doc.add_table(rows=1, cols=len(sorted_plos) + 1)
        table.style = "Table Grid"
        table.autofit = False
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cls._format_bold_center_cell(table.rows[0].cells[0], "CLOs")
        for idx, plo_id in enumerate(sorted_plos, start=1):
            cls._format_bold_center_cell(table.rows[0].cells[idx], f"PLO.{plo_id}")
        cls._apply_column_widths(table)
        return table

    @staticmethod
    def _format_bold_center_cell(cell, text: str) -> None:
        cell.text = text
        if not cell.paragraphs:
            return
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.bold = True
            r.font.name = "Times New Roman"

    @staticmethod
    def _find_matrix_table(doc: Document):
        for table in doc.tables:
            if is_matrix_table(table) and len(table.rows[0].cells) > 2:
                return table
        return None

    def _render_matrix(self, table, groups: list) -> None:
        from handlers.renderers.complex.clo_renderer import CLOSubRenderer

        ordered_groups = CLOSubRenderer.normalize_ordered_groups(groups)
        plo_col_map = self._extract_plo_columns(table.rows[0].cells)
        clear_table_data_rows(table, keep_rows=1)

        clo_counter = 1
        for group in ordered_groups:
            for c in (group.get("clos") or []):
                row = table.add_row()
                self._format_bold_center_cell(row.cells[0], str(clo_counter))
                self._fill_plo_ratings(row, c.get("plos") or [], plo_col_map)
                clo_counter += 1
        self._apply_column_widths(table)

    @staticmethod
    def _parse_matrix_widths_cm(matrix_column_widths, col_count: int) -> list[float]:
        if col_count <= 0:
            return []
        raw_vals: list[float] = []
        if isinstance(matrix_column_widths, str):
            raw_vals = [float(t) for t in re.findall(r"\d+(?:\.\d+)?", matrix_column_widths) if float(t) > 0]
        elif isinstance(matrix_column_widths, (list, tuple)):
            for item in matrix_column_widths:
                try:
                    val = float(item)
                    if val > 0:
                        raw_vals.append(val)
                except (TypeError, ValueError):
                    continue
        if not raw_vals:
            return [1.6] + [1.7] * max(col_count - 1, 0)
        if len(raw_vals) == 1:
            return [raw_vals[0]] * col_count
        if len(raw_vals) == 2:
            return [raw_vals[0]] + [raw_vals[1]] * max(col_count - 1, 0)
        if len(raw_vals) < col_count:
            return raw_vals + [raw_vals[-1]] * (col_count - len(raw_vals))
        return raw_vals[:col_count]

    @classmethod
    def _apply_column_widths(cls, table, matrix_column_widths=None) -> None:
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        col_count = len(getattr(table, "columns", []) or [])
        if col_count <= 0:
            return
        widths_cm = cls._parse_matrix_widths_cm(matrix_column_widths, col_count)
        widths_emu = [Cm(w) for w in widths_cm]
        dxa_vals = [int(round(w * 567)) for w in widths_cm]

        for row in table.rows:
            for idx, cell in enumerate(row.cells):
                if idx >= len(widths_emu):
                    continue
                cell.width = widths_emu[idx]
                tcPr = cell._element.get_or_add_tcPr()
                tcW = get_or_add_xml(tcPr, "tcW")
                tcW.set(wtag("w"), str(dxa_vals[idx]))
                tcW.set(wtag("type"), "dxa")
        for idx, col in enumerate(table.columns):
            if idx < len(widths_emu):
                col.width = widths_emu[idx]

    @staticmethod
    def _extract_plo_columns(header_cells) -> dict:
        mapping = {}
        for col_idx, cell in enumerate(header_cells[1:], start=1):
            nums = re.findall(r'\d+', cell.text)
            if nums:
                mapping[int(nums[0])] = col_idx
        return mapping

    @staticmethod
    def _fill_plo_ratings(row, plos: list, plo_col_map: dict) -> None:
        for col_idx in range(1, len(row.cells)):
            if row.cells[col_idx].paragraphs:
                row.cells[col_idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        for p in plos:
            plo_id = p.get("plo_id")
            rating = p.get("rating")
            if plo_id in plo_col_map and rating is not None:
                col_idx = plo_col_map[plo_id]
                if col_idx < len(row.cells):
                    cell = row.cells[col_idx]
                    cell.text = str(rating)
                    if cell.paragraphs:
                        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                        for r in cell.paragraphs[0].runs:
                            r.font.name = "Times New Roman"

    LEGEND_LEVELS = (
        "1: Không đáp ứng",
        "2: Ít đáp ứng",
        "3: Đáp ứng trung bình",
        "4: Đáp ứng nhiều",
        "5: Đáp ứng rất nhiều",
    )

    @classmethod
    def _ensure_matrix_legend(cls, doc: Document):
        for t in doc.tables:
            if is_legend_table(t):
                cls._format_legend_table(t)
                return t
        tbl = doc.add_table(rows=len(cls.LEGEND_LEVELS), cols=1)
        tbl.style = "Normal Table"
        last_idx = len(cls.LEGEND_LEVELS) - 1
        for r_idx, label in enumerate(cls.LEGEND_LEVELS):
            cls._format_legend_cell(tbl.rows[r_idx].cells[0], label, keep_next=(r_idx < last_idx))
        cls._format_legend_table(tbl)
        return tbl

    @classmethod
    def _format_legend_table(cls, tbl) -> None:
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        col_count = max(len(tbl.columns), 1)
        col_dxa = 5670 // col_count
        col_width = Cm(10.0 / col_count)
        for row in tbl.rows:
            get_or_add_xml(row._tr.get_or_add_trPr(), "cantSplit")
            for cell in row.cells:
                cell.width = col_width
                tc_w = get_or_add_xml(cell._element.get_or_add_tcPr(), "tcW")
                tc_w.set(wtag("w"), str(col_dxa))
                tc_w.set(wtag("type"), "dxa")
        cls._apply_legend_tbl_pr(tbl._tbl.find(wtag("tblPr")))

    @staticmethod
    def _apply_legend_tbl_pr(tbl_pr) -> None:
        if tbl_pr is None:
            return
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls

        tbl_w = get_or_add_xml(tbl_pr, "tblW")
        tbl_w.set(wtag("w"), "5670")
        tbl_w.set(wtag("type"), "dxa")
        existing_b = tbl_pr.find(wtag("tblBorders"))
        if existing_b is not None:
            tbl_pr.remove(existing_b)
        tbl_pr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                '<w:top w:val="nil"/><w:left w:val="nil"/>'
                '<w:bottom w:val="nil"/><w:right w:val="nil"/>'
                '<w:insideH w:val="nil"/><w:insideV w:val="nil"/>'
                "</w:tblBorders>"
            )
        )

    @staticmethod
    def _format_legend_cell(cell, text: str, keep_next: bool = False) -> None:
        cell.text = text
        if not text.strip():
            return
        for p in cell.paragraphs:
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            if keep_next:
                p.paragraph_format.keep_with_next = True
            for r in p.runs:
                r.italic = True
                r.font.name = "Times New Roman"
