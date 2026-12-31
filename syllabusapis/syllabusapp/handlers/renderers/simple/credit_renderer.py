from handlers.docx_utils import ReferenceCode
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class CreditSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.CREDIT}
    table_headers = [
        "Tổng số/Total",
        "Lý thuyết/Theory",
        "Thực hành/Practice",
        "Số giờ tự học/Self-study",
    ]
    require_reference_type = True
    initial_rows = 2
    expected_ref_type = dict

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "tổng số" in first_row_lower or "total" in first_row_lower

    def _populate_rows(self, table, ref_data: dict) -> None:
        theory = int(ref_data.get("number_theory") or 0)
        practice = int(ref_data.get("number_practice") or 0)
        self_study = int(ref_data.get("hour_self_study") or 0)
        vals = [str(theory + practice), str(theory), str(practice), str(self_study)]
        row = table.rows[1]
        for idx, val in enumerate(vals):
            if idx < len(row.cells):
                row.cells[idx].text = val
