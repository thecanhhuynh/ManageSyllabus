from handlers.docx_utils import ReferenceCode, merge_column_cells
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class CLOSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.COURSE_LEARNING_OUTCOMES}
    table_headers = ["Mục tiêu (CO)", "CĐR môn học (CLO)", "Nội dung/Content"]

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "cđr môn học" in first_row_lower or "cđr môn học (clo)" in first_row_lower

    def _populate_rows(self, table, ref_data: list) -> None:
        self._clear_data_rows(table, keep_rows=1)
        clo_counter = 1
        for co_idx, group in enumerate(ref_data, start=1):
            for clo in (group.get("clos") or []):
                row = table.add_row()
                row.cells[0].text = f"CO{co_idx}"
                row.cells[1].text = f"CLO{clo_counter}"
                row.cells[2].text = (clo.get("content") or "").strip()
                clo_counter += 1

        self._merge_co_column(table, ref_data)

    @staticmethod
    def _merge_co_column(table, groups: list) -> None:
        row_idx = 1
        for group in groups:
            num_clos = len(group.get("clos") or [])
            if num_clos > 1:
                merge_column_cells(table, 0, row_idx, row_idx + num_clos - 1)
            row_idx += num_clos
