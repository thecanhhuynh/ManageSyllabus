from handlers.docx_utils import ReferenceCode
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class RequirementSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.REQUIREMENT_SUBJECT}
    table_headers = ["STT/No.", "Môn học điều kiện/Requirements", "Mã môn học/Code"]

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "môn học điều kiện" in first_row_lower or "requirements" in first_row_lower

    def _on_empty(self, table) -> None:
        self._clear_data_rows(table, keep_rows=2)
        if len(table.rows) == 1:
            table.add_row()
        if len(table.rows) >= 2:
            table.rows[1].cells[0].text = "1"
            table.rows[1].cells[1].text = "Không có"
            table.rows[1].cells[2].text = ""

    def _populate_rows(self, table, ref_data: list) -> None:
        self._clear_data_rows(table, keep_rows=1)
        for idx, item in enumerate(ref_data, start=1):
            row = table.add_row()
            name = item.get("subject_name", "")
            code = item.get("subject_code", "")
            req_type_obj = item.get("requirement_type") or {}
            type_name = req_type_obj.get("name", "") if isinstance(req_type_obj, dict) else ""

            type_display = f"{type_name}\n" if type_name else ""
            row.cells[0].text = str(idx)
            row.cells[1].text = f"{type_display}{name}".strip()
            row.cells[2].text = str(code)
