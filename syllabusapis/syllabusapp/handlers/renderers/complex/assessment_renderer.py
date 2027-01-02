from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm

from handlers.docx_utils import ReferenceCode, get_or_add_xml, merge_column_cells
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class AssessmentSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.ASSESSMENT_METHOD, "assessment_methods"}
    table_headers = [
        "Thành phần đánh giá/Type of assessment",
        "Bài đánh giá\nAssessment methods",
        "Thời điểm\nAssessment time",
        "CĐR môn học/CLOs",
        "Tỷ lệ %\nWeight %",
    ]

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "thành phần đánh giá" in first_row_lower and "bài đánh giá" in first_row_lower

    def _create_table(self, doc: Document):
        table = doc.add_table(rows=1, cols=len(self.table_headers))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        for idx, h in enumerate(self.table_headers):
            cell = table.rows[0].cells[idx]
            cell.text = h
            if cell.paragraphs:
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.bold = True
                    r.font.name = "Times New Roman"
        return table

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        if not sub_section:
            return
        start_idx = int(sub_section.get("_table_start_idx") or 0)
        table = self._find_table(doc, start_idx=start_idx) or self._create_table(doc)
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, self.expected_ref_type):
            self._on_empty(table)
            return
        clo_index_map = self._resolve_clo_index_map(context)
        self._populate_rows(table, ref_data, clo_index_map=clo_index_map)
        self._post_render(table)

    @staticmethod
    def _resolve_clo_index_map(context: dict | None) -> dict[str, int]:
        if not isinstance(context, dict):
            return {}
        cached = context.get("_clo_index_map")
        return cached if isinstance(cached, dict) else {}

    def _populate_rows(
        self,
        table,
        ref_data: list,
        clo_index_map: dict[str, int] | None = None,
    ) -> None:
        self._clear_data_rows(table, keep_rows=1)
        groups = self._normalize_groups(ref_data)
        for g_idx, group in enumerate(groups, start=1):
            self._render_group(table, g_idx, group, clo_index_map=clo_index_map)

    def _post_render(self, table) -> None:
        self._apply_column_widths(table)

    @classmethod
    def _render_group(
        cls,
        table,
        g_idx: int,
        group: dict,
        clo_index_map: dict[str, int] | None = None,
    ) -> None:
        type_obj = group.get("type_assessment") or {}
        raw_type_name = type_obj.get("name", "") if isinstance(type_obj, dict) else str(type_obj)
        group_label = cls._format_group_name(g_idx, raw_type_name)
        methods = group.get("assessment_methods") or group.get("methods") or []
        if not methods:
            methods = [{"name": "", "time": "", "course_learning_outcomes": [], "weight": None}]

        start_row = len(table.rows)
        group_weight = 0.0

        for m_idx, m in enumerate(methods, start=1):
            row = table.add_row()
            weight_val = cls._extract_weight(m.get("weight"))
            if weight_val is not None:
                group_weight += weight_val
            cls._fill_method_row(
                row, g_idx, m_idx, group_label, m, clo_index_map=clo_index_map
            )

        cls._add_summary_row(table, group_weight)
        end_row = len(table.rows) - 1
        cls._merge_group_cells(table, start_row, end_row, group_label)
        cls._keep_group_rows_together(table, start_row, end_row)

    @staticmethod
    def _keep_group_rows_together(table, start_row: int, end_row: int) -> None:
        if end_row <= start_row:
            return
        for r_idx in range(start_row, end_row):
            seen_tcs = set()
            for cell in table.rows[r_idx].cells:
                if cell._tc in seen_tcs:
                    continue
                seen_tcs.add(cell._tc)
                for para in cell.paragraphs:
                    p_pr = get_or_add_xml(para._p, "pPr", insert_first=True)
                    get_or_add_xml(p_pr, "keepNext")

    @staticmethod
    def _extract_weight(raw_weight) -> float | None:
        if raw_weight is None or raw_weight == "":
            return None
        clean_str = str(raw_weight).replace("%", "").strip()
        try:
            return float(clean_str)
        except ValueError:
            return None

    @classmethod
    def _fill_method_row(
        cls,
        row,
        g_idx: int,
        m_idx: int,
        group_label: str,
        method: dict,
        clo_index_map: dict[str, int] | None = None,
    ) -> None:
        m_name = cls._format_method_name(g_idx, m_idx, method.get("name", ""))
        clo_str = cls._format_clos(method, clo_index_map=clo_index_map)
        w_val = cls._extract_weight(method.get("weight"))
        w_str = f"{int(w_val) if w_val.is_integer() else w_val}%" if w_val is not None else ""

        cls._set_cell(row.cells[0], group_label, WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[1], m_name, WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[2], method.get("time") or "", WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[3], clo_str, WD_ALIGN_PARAGRAPH.CENTER)
        cls._set_cell(row.cells[4], w_str, WD_ALIGN_PARAGRAPH.CENTER)

    @classmethod
    def _add_summary_row(cls, table, group_weight: float) -> None:
        row = table.add_row()
        w_str = f"{int(group_weight) if group_weight.is_integer() else group_weight}%" if group_weight > 0 else ""
        cls._set_cell(row.cells[0], "", WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[1], "Tổng cộng", WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[2], "", WD_ALIGN_PARAGRAPH.LEFT)
        cls._set_cell(row.cells[3], "", WD_ALIGN_PARAGRAPH.CENTER)
        cls._set_cell(row.cells[4], w_str, WD_ALIGN_PARAGRAPH.CENTER)

    @classmethod
    def _merge_group_cells(cls, table, start_row: int, end_row: int, group_label: str) -> None:
        start_cell = merge_column_cells(table, 0, start_row, end_row)
        if start_cell is None:
            return
        start_cell.text = group_label
        start_cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if start_cell.paragraphs:
            start_cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            for r in start_cell.paragraphs[0].runs:
                r.font.name = "Times New Roman"

    @classmethod
    def _apply_column_widths(cls, table) -> None:
        widths = [Cm(3.9), Cm(4.0), Cm(3.5), Cm(3.0), Cm(1.6)]
        for row in table.rows:
            for idx, w in enumerate(widths):
                if idx < len(row.cells):
                    row.cells[idx].width = w
        for idx, w in enumerate(widths):
            if idx < len(table.columns):
                table.columns[idx].width = w

    @classmethod
    def _normalize_groups(cls, ref_data: list) -> list:
        if not ref_data or not isinstance(ref_data, list):
            return []
        if isinstance(ref_data[0], dict) and ("type_assessment" in ref_data[0] or "assessment_methods" in ref_data[0]):
            return ref_data
        grouped = {}
        for item in ref_data:
            if not isinstance(item, dict):
                continue
            type_name = item.get("type_name") or item.get("type") or "Đánh giá"
            if type_name not in grouped:
                grouped[type_name] = []
            grouped[type_name].append({
                "name": item.get("method_name") or item.get("method") or item.get("name") or "",
                "time": item.get("time") or "",
                "clo": item.get("clo") or "",
                "weight": item.get("weight"),
                "course_learning_outcomes": item.get("course_learning_outcomes") or [],
            })
        return [
            {
                "type_assessment": {"name": t_name},
                "assessment_methods": methods,
            }
            for t_name, methods in grouped.items()
        ]

    @staticmethod
    def _format_group_name(g_idx: int, raw_name: str) -> str:
        name = (raw_name or "").strip()
        prefix = f"A{g_idx}."
        if not name:
            return f"A{g_idx}. Đánh giá"
        if name.startswith(prefix):
            return name
        return f"{prefix} {name}"

    @staticmethod
    def _format_method_name(g_idx: int, m_idx: int, raw_name: str) -> str:
        name = (raw_name or "").strip()
        prefix = f"A.{g_idx}.{m_idx}"
        if not name:
            return prefix
        if name.startswith(prefix):
            return name
        if name.startswith("A."):
            return name
        return f"{prefix}. {name}"

    @staticmethod
    def _format_clos(
        method: dict, clo_index_map: dict[str, int] | None = None
    ) -> str:
        clos = method.get("course_learning_outcomes") or []
        if not clos:
            return str(method.get("clo") or "")
        lookup = clo_index_map or {}
        ordered_nums: list[int] = []
        fallback_labels: list[str] = []
        for idx, c in enumerate(clos):
            if isinstance(c, dict):
                clo_id = c.get("id")
                if clo_id is not None and str(clo_id) in lookup:
                    num = lookup[str(clo_id)]
                    if num not in ordered_nums:
                        ordered_nums.append(num)
                    continue
                pos = c.get("position", idx + 1)
                label = f"CLO{pos}"
                if label not in fallback_labels:
                    fallback_labels.append(label)
            elif str(c) in lookup:
                num = lookup[str(c)]
                if num not in ordered_nums:
                    ordered_nums.append(num)
        ordered_nums.sort()
        labels = [f"CLO{num}" for num in ordered_nums] + fallback_labels
        return ", ".join(labels)

    @staticmethod
    def _set_cell(cell, text: str, align=WD_ALIGN_PARAGRAPH.LEFT) -> None:
        cell.text = text
        if not cell.paragraphs:
            return
        p = cell.paragraphs[0]
        p.alignment = align
        for r in p.runs:
            r.font.name = "Times New Roman"
