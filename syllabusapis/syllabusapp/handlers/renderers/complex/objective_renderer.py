from handlers.docx_utils import ReferenceCode, get_or_add_xml, wtag
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class ObjectiveSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.OBJECTIVE_OUTCOMES}
    table_headers = ["Mục tiêu/Objective", "Mô tả/Content", "CĐR CTĐT (PLO)"]

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "mục tiêu môn học" in first_row_lower and "plo" in first_row_lower

    def _populate_rows(self, table, ref_data: list) -> None:
        self._clear_data_rows(table, keep_rows=1)
        for idx, item in enumerate(ref_data, start=1):
            row = table.add_row()
            content = (item.get("content") or "").strip()
            plos = item.get("programme_learning_outcomes") or []
            plo_names = [
                p.get("name", "") for p in plos if isinstance(p, dict) and p.get("name")
            ]

            row.cells[0].text = f"CO{idx}"
            row.cells[1].text = content
            row.cells[2].text = " ".join(plo_names)

    def _post_render(self, table) -> None:
        prev = table._tbl.getprevious()
        if prev is not None and prev.tag == wtag("p"):
            p_pr = get_or_add_xml(prev, "pPr", insert_first=True)
            get_or_add_xml(p_pr, "keepNext")
        tbl_pr = getattr(table._tbl, "tblPr", None)
        if tbl_pr is not None:
            floating = tbl_pr.find(wtag("tblpPr"))
            if floating is not None:
                tbl_pr.remove(floating)
