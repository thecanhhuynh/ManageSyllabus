from docx.enum.text import WD_ALIGN_PARAGRAPH

from handlers.activity_utils import build_schedule_activity_specs, extract_session_activity
from .header_builder import style_schedule_cell
from .schedule_helpers import (
    detect_schedule_header_count,
    format_schedule_assessments,
    format_schedule_clos,
    format_schedule_materials,
    has_schedule_total_row,
)


class ScheduleRowBuilder:

    @staticmethod
    def detect_header_count(table) -> int:
        return detect_schedule_header_count(table, default=1)

    @staticmethod
    def format_number(val) -> str:
        if val is None or val == 0:
            return ""
        try:
            num = float(val)
        except (ValueError, TypeError):
            return ""
        if num <= 0:
            return ""
        return str(int(num)) if num.is_integer() else str(num)

    @staticmethod
    def format_clos_text(clos, clo_index_map: dict[str, int] | None = None) -> str:
        return format_schedule_clos(clos, clo_index_map=clo_index_map)

    @staticmethod
    def format_assessments_text(assessments) -> str:
        return format_schedule_assessments(assessments)

    @classmethod
    def format_materials_text(
        cls, materials, material_index_map: dict[str, int] | None = None
    ) -> str:
        return format_schedule_materials(materials, material_index_map=material_index_map)

    @staticmethod
    def resolve_session_col_alignment(col_idx: int, act_count: int):
        if col_idx in {0, 2}:
            return WD_ALIGN_PARAGRAPH.CENTER
        if col_idx == 1:
            return WD_ALIGN_PARAGRAPH.LEFT
        act_end = 3 + 2 * act_count
        if 3 <= col_idx < act_end:
            is_hours_col = (col_idx - 3) % 2 == 1
            return WD_ALIGN_PARAGRAPH.CENTER if is_hours_col else WD_ALIGN_PARAGRAPH.LEFT
        return WD_ALIGN_PARAGRAPH.CENTER

    @classmethod
    def align_session_cells(cls, row, act_count: int = 3) -> None:
        for ci, cell in enumerate(row.cells):
            align = cls.resolve_session_col_alignment(ci, act_count)
            style_schedule_cell(cell, align=align)

    @classmethod
    def fill_session_row(
        cls,
        row,
        item: dict,
        activity_specs: list[dict] | None = None,
        material_index_map: dict[str, int] | None = None,
        clo_index_map: dict[str, int] | None = None,
    ) -> list[float]:
        specs = activity_specs or build_schedule_activity_specs()
        expected_cols = 5 + 2 * len(specs)
        if len(row.cells) > 0:
            row.cells[0].text = str(item.get("session_no", 1))
        if len(row.cells) > 1:
            row.cells[1].text = (item.get("content") or "").strip()
        if len(row.cells) > 2:
            row.cells[2].text = cls.format_clos_text(
                item.get("course_learning_outcomes"),
                clo_index_map=clo_index_map,
            )

        hours_list = [0.0] * len(specs)
        if len(row.cells) >= expected_cols:
            for idx, spec in enumerate(specs):
                act_text, act_hrs = extract_session_activity(item, spec["name"], spec["category"])
                row.cells[3 + 2 * idx].text = act_text
                row.cells[4 + 2 * idx].text = cls.format_number(act_hrs)
                hours_list[idx] = act_hrs
            assess_col = 3 + 2 * len(specs)
            row.cells[assess_col].text = cls.format_assessments_text(item.get("assessments"))
            row.cells[assess_col + 1].text = cls.format_materials_text(
                item.get("learning_materials"),
                material_index_map=material_index_map,
            )

        cls.align_session_cells(row, len(specs))
        return hours_list

    @staticmethod
    def detach_total_row(table, header_count: int):
        if not has_schedule_total_row(table, min_rows=header_count + 1):
            return None
        total_tr = table.rows[-1]._tr
        total_tr.getparent().remove(total_tr)
        return total_tr

    @classmethod
    def update_total_row(cls, row, totals: list[float]) -> None:
        for idx, total_val in enumerate(totals):
            col_idx = 4 + 2 * idx
            if col_idx < len(row.cells) and total_val > 0:
                row.cells[col_idx].text = cls.format_number(total_val)
        for cell in row.cells:
            style_schedule_cell(cell, bold=True)

    @classmethod
    def populate_schedule_table(
        cls,
        table,
        items: list,
        activity_specs: list[dict] | None = None,
        material_index_map: dict[str, int] | None = None,
        clo_index_map: dict[str, int] | None = None,
    ) -> None:
        if not items:
            return
        specs = activity_specs or build_schedule_activity_specs()
        header_count = cls.detect_header_count(table)
        total_tr = cls.detach_total_row(table, header_count)

        while len(table.rows) > header_count:
            tr = table.rows[-1]._tr
            tr.getparent().remove(tr)

        totals = [0.0] * len(specs)
        for item in items:
            row = table.add_row()
            row_hours = cls.fill_session_row(
                row,
                item,
                specs,
                material_index_map=material_index_map,
                clo_index_map=clo_index_map,
            )
            for idx, hrs in enumerate(row_hours):
                totals[idx] += hrs

        if total_tr is not None:
            if len(table.rows) > header_count:
                from handlers.docx_utils import get_or_add_xml
                for cell in table.rows[-1].cells:
                    for para in cell.paragraphs:
                        p_pr = get_or_add_xml(para._p, "pPr", insert_first=True)
                        get_or_add_xml(p_pr, "keepNext")
            table._tbl.append(total_tr)
            cls.update_total_row(table.rows[-1], totals)
