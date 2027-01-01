from abc import abstractmethod

from docx import Document

from handlers.docx_utils import clear_table_data_rows, set_cell_bold_text
from handlers.renderers.base_sub_renderer import BaseSubRenderer


class BaseTableSubRenderer(BaseSubRenderer):
    """Template Method cho các sub-renderer đổ dữ liệu danh sách vào bảng chuẩn DOCX."""

    supported_codes: set[str] = set()
    table_headers: list[str] = []
    require_reference_type: bool = False
    initial_rows: int = 1
    expected_ref_type: type = list

    def can_render(self, sub_section: dict) -> bool:
        if not isinstance(sub_section, dict):
            return False
        if self.require_reference_type and sub_section.get("type") != "reference":
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code in self.supported_codes

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        if not sub_section:
            return
        start_idx = int(sub_section.get("_table_start_idx") or 0)
        table = self._find_table(doc, start_idx=start_idx)
        if not table:
            table = self._create_table(doc)

        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, self.expected_ref_type):
            self._on_empty(table)
            return

        self._populate_rows(table, ref_data)
        self._post_render(table)

    def _find_table(self, doc: Document, start_idx: int = 0):
        for table in doc.tables[start_idx:]:
            if len(table.rows) < self.initial_rows:
                continue
            first_row = " ".join(c.text.strip() for c in table.rows[0].cells).lower()
            if self._matches_table_header(first_row):
                return table
        return None

    def _create_table(self, doc: Document):
        table = doc.add_table(rows=self.initial_rows, cols=len(self.table_headers))
        table.style = "Table Grid"
        for idx, header in enumerate(self.table_headers):
            set_cell_bold_text(table.rows[0].cells[idx], header)
        return table

    @staticmethod
    def _clear_data_rows(table, keep_rows: int = 1) -> None:
        clear_table_data_rows(table, keep_rows=keep_rows)

    @abstractmethod
    def _matches_table_header(self, first_row_lower: str) -> bool:
        pass

    @abstractmethod
    def _populate_rows(self, table, ref_data) -> None:
        pass

    def _on_empty(self, table) -> None:
        return None

    def _post_render(self, table) -> None:
        return None
