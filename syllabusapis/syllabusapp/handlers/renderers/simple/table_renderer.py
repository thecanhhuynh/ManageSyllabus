"""handlers/renderers/simple/table_renderer.py

Sub-Renderer generic xử lý các tiểu mục dạng bảng (Table Sub-Sections).
Dựng bảng dữ liệu động từ schema được thiết kế qua TableSchemaBuilder.
Tuân thủ Clean Code: SRP, Guard Clauses, hàm <= 30 dòng.
"""

import re
from docx import Document
from handlers.docx_utils import set_cell_bold_text
from handlers.renderers.base_sub_renderer import BaseSubRenderer


class TableSubRenderer(BaseSubRenderer):
    """Render các tiểu mục dạng bảng (Table) vào tài liệu DOCX."""

    def can_render(self, sub_section: dict) -> bool:
        """Kiểm tra tiểu mục có phải dạng bảng (table) không."""
        if not isinstance(sub_section, dict):
            return False
        return sub_section.get("type") == "table"

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        """Render tiêu đề và bảng dữ liệu động theo schema."""
        if not doc or not sub_section:
            return

        schema = self._resolve_schema(sub_section, context)
        if not schema or not isinstance(schema, dict):
            return

        columns = schema.get("columns", [])
        if not columns:
            return

        self._render_heading(doc, sub_section)
        self._create_table_element(doc, schema)

    @staticmethod
    def _resolve_schema(sub_section: dict, context: dict) -> dict | None:
        """Lấy schema bảng từ tiểu mục hoặc ngữ cảnh render."""
        schema = sub_section.get("table_schema")
        if isinstance(schema, dict) and schema.get("columns"):
            return schema

        data = sub_section.get("data")
        if isinstance(data, dict) and data.get("columns"):
            return data

        code = sub_section.get("code")
        if code and isinstance(context, dict):
            ctx_data = context.get(code)
            if isinstance(ctx_data, dict) and ctx_data.get("columns"):
                return ctx_data

        return None

    @staticmethod
    def _render_heading(doc: Document, sub_section: dict) -> None:
        """Thêm đoạn tiêu đề in đậm trước bảng dữ liệu."""
        name = (sub_section.get("name") or "").strip()
        position = sub_section.get("position")
        if not name:
            return

        # Regex kiểm tra tên mục đã có sẵn số thứ tự đầu dòng (vd: "1. ", "2) ")
        # để tránh ghép bị lặp dạng "1. 1. Tên mục".
        label = name
        if position and not re.match(r"^\d+[\.\)\-]\s+", name):
            label = f"{position}. {name}"

        p = doc.add_paragraph()
        run = p.add_run(label)
        run.bold = True

    # [Kỹ thuật: Extract Method (SRP) làm phẳng vòng lặp]
    # Tách việc gán chữ + in đậm của 1 ô header ra helper riêng để hàm tạo bảng
    # không phải lồng 3 cấp vòng lặp (cột -> đoạn -> run).
    @staticmethod
    def _set_bold_cell_text(cell, text: str) -> None:
        """Gán nội dung văn bản và bật in đậm cho toàn bộ run trong một ô."""
        cell.text = text
        for p in cell.paragraphs:
            for r in p.runs:
                r.font.bold = True

    @classmethod
    def _create_table_element(cls, doc: Document, schema: dict):
        """Khởi tạo và điền dữ liệu cho bảng theo schema cột."""
        raw_columns = list(schema.get("columns", []))
        first_col_header = schema.get("firstColumnHeader")
        rows = schema.get("rows", [])

        # Tự động chèn thêm cột đầu "rowTitle" nếu bảng có tiêu đề hàng (ma trận).
        columns = []
        if first_col_header or any("rowTitle" in r for r in rows if isinstance(r, dict)):
            columns.append({"field": "rowTitle", "headerName": first_col_header or "Tiêu đề hàng"})
        columns.extend(raw_columns)

        if not columns:
            return None

        # Nếu chưa có dữ liệu hàng nào, tạo 1 hàng trống mẫu để bảng vẫn có khung.
        if not rows:
            rows = [{col.get("field") or col.get("id"): "" for col in columns}]

        table = doc.add_table(rows=len(rows) + 1, cols=len(columns))
        table.style = "Table Grid"

        for c_idx, col in enumerate(columns):
            h_text = str(col.get("headerName") or col.get("name") or col.get("field") or f"Cột {c_idx + 1}")
            cls._set_bold_cell_text(table.rows[0].cells[c_idx], h_text)
            set_cell_bold_text(table.rows[0].cells[c_idx], h_text)

        for r_idx, row_data in enumerate(rows):
            row_cells = table.rows[r_idx + 1].cells
            for c_idx, col in enumerate(columns):
                f_name = col.get("field") or col.get("id") or f"c_{c_idx + 1}"
                val = row_data.get(f_name, "")
                row_cells[c_idx].text = str(val) if val is not None else ""

        return table
