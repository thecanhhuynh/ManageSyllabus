"""Builder điền dữ liệu từng buổi học, căn lề ô và tính dòng tổng số giờ."""
from docx.enum.text import WD_ALIGN_PARAGRAPH

from handlers.activity_utils import build_schedule_activity_specs, extract_session_activity
from .header_builder import style_schedule_cell


class ScheduleRowBuilder:
    """Xử lý định dạng dữ liệu buổi học, điền hàng và cập nhật dòng tổng cộng."""

    @staticmethod
    def detect_header_count(table) -> int:
        """Xác định số dòng tiêu đề dựa trên dòng đánh số (1)."""
        for idx, row in enumerate(table.rows):
            cell_0_text = row.cells[0].text.strip() if row.cells else ""
            if cell_0_text == "(1)" or "(1)" in cell_0_text:
                return idx + 1
        return 1

    @staticmethod
    def format_number(val) -> str:
        """Định dạng số giờ dương thành chuỗi gọn, bỏ giá trị 0."""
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
    def format_clos_text(clos) -> str:
        """Định dạng danh sách CLO của buổi học thành chuỗi."""
        if not clos:
            return ""
        if isinstance(clos, str):
            return clos
        parts = []
        for idx, c in enumerate(clos):
            if isinstance(c, dict):
                pos = c.get("position") or c.get("name") or c.get("id") or (idx + 1)
                parts.append(str(pos))
            elif isinstance(c, (int, str)):
                parts.append(str(c))
        return "\n".join(parts)

    @staticmethod
    def format_assessments_text(assessments) -> str:
        """Định dạng danh sách bài đánh giá của buổi học."""
        if not assessments:
            return ""
        if isinstance(assessments, str):
            return assessments
        parts = []
        for a in assessments:
            if isinstance(a, dict):
                name = a.get("name") or a.get("code") or (f"A{a.get('id')}" if a.get("id") else "")
                if name:
                    parts.append(name.strip())
            elif isinstance(a, str):
                parts.append(a.strip())
        return "\n".join(parts)

    @staticmethod
    def _resolve_material_index(item, idx: int, index_map: dict[str, int] | None) -> str:
        """Tra cứu số thứ tự [n] của học liệu theo bảng ánh xạ mục Học liệu."""
        lookup = index_map or {}
        if isinstance(item, dict):
            mat_id = item.get("id")
            if mat_id is not None and f"id:{mat_id}" in lookup:
                return f"[{lookup[f'id:{mat_id}']}]"
            mat_name = (item.get("name") or "").strip().lower()
            if mat_name and f"name:{mat_name}" in lookup:
                return f"[{lookup[f'name:{mat_name}']}]"
            fallback = item.get("order") or item.get("position") or (idx + 1)
            return f"[{fallback}]"
        raw = str(item).strip()
        if f"id:{raw}" in lookup:
            return f"[{lookup[f'id:{raw}']}]"
        if f"name:{raw.lower()}" in lookup:
            return f"[{lookup[f'name:{raw.lower()}']}]"
        return raw if raw.startswith("[") else f"[{raw}]"

    @classmethod
    def format_materials_text(
        cls, materials, material_index_map: dict[str, int] | None = None
    ) -> str:
        """Định dạng danh sách học liệu theo ký hiệu [n] khớp thứ tự mục Học liệu."""
        if not materials:
            return ""
        if isinstance(materials, str):
            return materials
        parts = []
        for idx, m in enumerate(materials):
            if not isinstance(m, (dict, int, str)):
                continue
            token = cls._resolve_material_index(m, idx, material_index_map)
            if token not in parts:
                parts.append(token)
        return "".join(parts)

    @staticmethod
    def resolve_session_col_alignment(col_idx: int, act_count: int):
        """Xác định kiểu căn lề ngang cho từng cột dữ liệu."""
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
        """Căn lề và đặt cỡ chữ cho các ô trong dòng buổi học."""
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
    ) -> list[float]:
        """Điền dữ liệu một buổi học vào dòng và trả về số giờ."""
        specs = activity_specs or build_schedule_activity_specs()
        expected_cols = 5 + 2 * len(specs)
        if len(row.cells) > 0:
            row.cells[0].text = str(item.get("session_no", 1))
        if len(row.cells) > 1:
            row.cells[1].text = (item.get("content") or "").strip()
        if len(row.cells) > 2:
            row.cells[2].text = cls.format_clos_text(item.get("course_learning_outcomes"))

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
        """Tách tạm dòng tổng cộng ở cuối bảng để chèn lại sau."""
        if len(table.rows) <= header_count:
            return None
        last_cell = table.rows[-1].cells[0].text.strip().lower()
        if "tổng cộng" not in last_cell and "total" not in last_cell:
            return None
        total_tr = table.rows[-1]._tr
        total_tr.getparent().remove(total_tr)
        return total_tr

    @classmethod
    def update_total_row(cls, row, totals: list[float]) -> None:
        """Cập nhật tổng số giờ và định dạng in đậm dòng tổng."""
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
    ) -> None:
        """Điền toàn bộ buổi học vào bảng và cập nhật tổng giờ."""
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
                row, item, specs, material_index_map=material_index_map
            )
            for idx, hrs in enumerate(row_hours):
                totals[idx] += hrs

        if total_tr is not None:
            table._tbl.append(total_tr)
            cls.update_total_row(table.rows[-1], totals)
