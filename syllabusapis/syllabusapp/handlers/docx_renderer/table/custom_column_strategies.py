"""Strategy Pattern chèn Custom Columns cho từng dạng bảng DOCX."""
from abc import ABC, abstractmethod
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from syllabuses.models import CustomColumnValue, Syllabus
from .width_calculator import SCHEDULE_TABLE_CODES, TableWidthCalculator

NESTED_TABLES = {"course_learning_outcomes", "assessment_method"}
CREDIT_NUMERIC_COLUMN_TYPES = {"int", "decimal", "float", "number"}


def is_key_value_table(table) -> bool:
    """Bảng key-value: 2 cột, mỗi row là [label, value]."""
    if not getattr(table, "rows", None) or len(table.rows) == 0:
        return False
    return len(table.rows[0].cells) == 2 and len(table.rows) >= 2


def resolve_custom_value(col: dict, syllabus: Syllabus | None, object_id: str) -> str:
    """Tra cứu giá trị cột tùy biến theo object_id hoặc trả về mặc định."""
    fallback = col.get("default_value", "") or "-"
    if not syllabus:
        return str(fallback)
    col_key = col.get("column_key")
    if not col_key:
        return str(fallback)
    val_obj = CustomColumnValue.objects.filter(
        column__column_key=col_key,
        object_id=str(object_id),
    ).first()
    if not val_obj:
        return str(fallback)
    return str(val_obj.value or fallback)


def split_credit_custom_columns(
    custom_columns: list[dict] | None,
) -> tuple[list[dict], list[dict]]:
    """Tách custom columns của bảng credit: từ 2 cột trở lên thì cột text xuống hàng hybrid."""
    if not custom_columns or len(custom_columns) < 2:
        return list(custom_columns or []), []
    grid_cols, hybrid_cols = [], []
    for col in custom_columns:
        col_type = str(col.get("column_type") or "text").strip().lower()
        target = grid_cols if col_type in CREDIT_NUMERIC_COLUMN_TYPES else hybrid_cols
        target.append(col)
    return grid_cols, hybrid_cols


def append_horizontal_custom_columns(
    table,
    custom_columns: list[dict] | None,
    syllabus: Syllabus | None,
    object_ids: list[str] | None,
) -> None:
    """Thêm các cột tùy biến theo chiều ngang vào bên phải bảng."""
    if not custom_columns:
        return
    for col in custom_columns:
        table.add_column(Inches(1.0))
        table.rows[0].cells[-1].text = col.get("column_label", "")
        for row_idx, row in enumerate(table.rows[1:], start=1):
            obj_id = object_ids[row_idx - 1] if object_ids and row_idx <= len(object_ids) else str(row_idx)
            row.cells[-1].text = resolve_custom_value(col, syllabus, obj_id)


class CustomColumnStrategy(ABC):
    """Abstract Strategy chèn cột tùy biến vào một bảng DOCX cụ thể."""

    @abstractmethod
    def can_apply(self, table, table_code: str | None) -> bool:
        """Kiểm tra chiến lược này có áp dụng cho bảng hiện tại hay không."""

    @abstractmethod
    def append(
        self,
        table,
        custom_columns: list[dict],
        syllabus: Syllabus | None,
        object_ids: list[str] | None,
        table_code: str | None = None,
        block_config: dict | None = None,
    ) -> None:
        """Thực thi chèn cột tùy biến vào bảng."""


class KeyValueColumnStrategy(CustomColumnStrategy):
    """Chèn cột tùy biến dạng hàng mới [nhãn, giá trị] vào cuối bảng Key-Value."""

    def can_apply(self, table, table_code: str | None) -> bool:
        return is_key_value_table(table)

    def append(self, table, custom_columns, syllabus, object_ids, table_code=None, block_config=None) -> None:
        col_widths = (Inches(2.275), Inches(4.225))
        for col in custom_columns:
            new_row = table.add_row()
            new_row.cells[0].text = col.get("column_label", "")
            new_row.cells[1].text = col.get("default_value", "") or "-"
            new_row.cells[0].width = col_widths[0]
            new_row.cells[1].width = col_widths[1]


class ScheduleColumnStrategy(CustomColumnStrategy):
    """Chèn cột tùy biến vào bảng kế hoạch giảng dạy có header 4 tầng và dòng tổng."""

    def can_apply(self, table, table_code: str | None) -> bool:
        return table_code in SCHEDULE_TABLE_CODES

    def append(self, table, custom_columns, syllabus, object_ids, table_code=None, block_config=None) -> None:
        if not getattr(table, "rows", None) or len(table.rows) < 4:
            return
        header_count = self.detect_header_count(table)
        has_total = self.has_total_row(table)
        data_end_idx = len(table.rows) - 1 if has_total else len(table.rows)
        group_key = self.detect_group_key(table)

        for col in custom_columns:
            table.add_column(Inches(1.0))
            col_idx = len(table.columns) - 1
            if header_count >= 2:
                top_cell = table.cell(0, col_idx)
                top_cell.merge(table.cell(header_count - 2, col_idx))
                top_cell.text = col.get("column_label", "")
                table.cell(header_count - 1, col_idx).text = f"({col_idx + 1})"
            else:
                table.rows[0].cells[col_idx].text = col.get("column_label", "")

            for row_idx in range(header_count, data_end_idx):
                data_offset = row_idx - header_count
                session_no = table.rows[row_idx].cells[0].text.strip() or str(data_offset + 1)
                obj_id = object_ids[data_offset] if object_ids and data_offset < len(object_ids) else session_no
                table.rows[row_idx].cells[col_idx].text = self.resolve_row_value(
                    col, syllabus, group_key, session_no, obj_id
                )

            if has_total:
                table.rows[-1].cells[col_idx].text = "x"

        self.style_custom_cells(table, header_count, has_total)
        TableWidthCalculator.apply_column_width(table, table_code=table_code, block_config=block_config)

    @staticmethod
    def detect_group_key(table) -> str:
        """Xác định nhóm lớp của bảng lịch giảng dạy từ đoạn văn đứng trước."""
        prev = table._element.getprevious()
        if prev is None:
            return "morning"
        prev_text = "".join(prev.itertext()).strip().lower()
        if "thực hành" in prev_text or "practice" in prev_text:
            return "practice"
        if "chiều" in prev_text or "tối" in prev_text or "evening" in prev_text:
            return "evening"
        return "morning"

    @staticmethod
    def resolve_row_value(col: dict, syllabus: Syllabus | None, group_key: str, session_no: str, fallback_obj_id: str) -> str:
        """Tra cứu giá trị cột tùy biến cho từng dòng buổi học theo nhóm lớp."""
        fallback = col.get("default_value", "") or "-"
        col_key = col.get("column_key")
        if not syllabus or not col_key:
            return str(fallback)
        candidates = [f"{group_key}_{session_no}", str(fallback_obj_id), str(session_no)]
        matched = {
            v.object_id: v.value
            for v in CustomColumnValue.objects.filter(column__column_key=col_key, object_id__in=candidates)
        }
        for key in candidates:
            if key in matched and matched[key] is not None:
                return str(matched[key] or fallback)
        return str(fallback)

    @staticmethod
    def detect_header_count(table) -> int:
        """Xác định số dòng tiêu đề của bảng kế hoạch giảng dạy."""
        for idx, row in enumerate(table.rows):
            cell_0_text = row.cells[0].text.strip() if row.cells else ""
            if "(1)" in cell_0_text:
                return idx + 1
        return 4 if len(table.rows) >= 4 else 1

    @staticmethod
    def has_total_row(table) -> bool:
        """Kiểm tra dòng cuối bảng kế hoạch giảng dạy có phải dòng tổng không."""
        if len(table.rows) < 2:
            return False
        last_text = table.rows[-1].cells[0].text.strip().lower()
        return "tổng cộng" in last_text or "total" in last_text

    @classmethod
    def style_custom_cells(cls, table, header_count: int, has_total: bool) -> None:
        """Căn chỉnh và định dạng font cho cột tùy biến mới thêm vào lịch học."""
        if not table.rows:
            return
        data_end_idx = len(table.rows) - 1 if has_total else len(table.rows)
        for row_idx, row in enumerate(table.rows):
            cell = row.cells[-1]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            is_header = row_idx < header_count - 1
            is_sub_header = row_idx == header_count - 1
            is_data = not is_header and not is_sub_header and row_idx < data_end_idx
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if is_data else WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    run.font.size = Pt(9.5)
                    if is_header:
                        run.bold = True
                    elif is_sub_header:
                        run.italic = True


class CreditColumnStrategy(CustomColumnStrategy):
    """Chèn cột tùy biến cho bảng tín chỉ theo chiến lược Hybrid (số ngang, chữ xuống hàng gộp)."""

    def can_apply(self, table, table_code: str | None) -> bool:
        return table_code == "credit"

    def append(self, table, custom_columns, syllabus, object_ids, table_code=None, block_config=None) -> None:
        grid_cols, hybrid_cols = split_credit_custom_columns(custom_columns)
        append_horizontal_custom_columns(table, grid_cols, syllabus, object_ids)
        self.append_hybrid_rows(table, hybrid_cols, syllabus, object_ids)

    @classmethod
    def append_hybrid_rows(cls, table, hybrid_cols: list[dict] | None, syllabus: Syllabus | None, object_ids: list[str] | None) -> None:
        """Thêm các hàng gộp ô ở cuối bảng tín chỉ cho các cột văn bản."""
        if not hybrid_cols or not getattr(table, "rows", None):
            return
        grid_len = len(table.rows[0].cells)
        if grid_len <= 0:
            return
        obj_id = object_ids[0] if object_ids else "1"
        split_col = max(1, grid_len // 2)
        for idx in range(0, len(hybrid_cols), 2):
            row = table.add_row()
            left_col = hybrid_cols[idx]
            right_col = hybrid_cols[idx + 1] if idx + 1 < len(hybrid_cols) else None
            if right_col is None or grid_len < 2:
                cls._merge_and_fill_cell(row, 0, grid_len - 1, left_col, syllabus, obj_id)
                continue
            cls._merge_and_fill_cell(row, 0, split_col - 1, left_col, syllabus, obj_id)
            cls._merge_and_fill_cell(row, split_col, grid_len - 1, right_col, syllabus, obj_id)

    @staticmethod
    def _merge_and_fill_cell(row, start_col: int, end_col: int, col: dict, syllabus: Syllabus | None, obj_id: str) -> None:
        """Gộp ô theo phạm vi cột và điền cặp nhãn-giá trị cho bảng tín chỉ."""
        cell = row.cells[start_col]
        if end_col > start_col:
            cell.merge(row.cells[end_col])
        label = (col.get("column_label") or col.get("column_key") or "Tùy biến").strip()
        value = resolve_custom_value(col, syllabus, obj_id)
        cell.text = ""
        para = cell.paragraphs[0]
        para.clear()
        lbl_run = para.add_run(f"{label}: ")
        lbl_run.bold = True
        para.add_run(str(value))


class NestedColumnStrategy(CustomColumnStrategy):
    """Chèn cột tùy biến ngang rồi gộp dọc cấp root cho bảng lồng (CLO, Assessment)."""

    def can_apply(self, table, table_code: str | None) -> bool:
        return table_code in NESTED_TABLES

    def append(self, table, custom_columns, syllabus, object_ids, table_code=None, block_config=None) -> None:
        append_horizontal_custom_columns(table, custom_columns, syllabus, object_ids)
        self.merge_nested_columns(table, custom_columns)

    @classmethod
    def merge_nested_columns(cls, table, custom_columns: list[dict]) -> None:
        """Gộp dọc các cột tùy biến cấp root theo nhóm của cột đầu tiên."""
        if not custom_columns or not table or not table.rows:
            return
        num_core_cols = len(table.rows[0].cells) - len(custom_columns)
        groups = cls.detect_groups_in_column0(table)
        if not groups:
            return
        for col_idx, col in enumerate(custom_columns):
            if col.get("level") != "root":
                continue
            cls.merge_column_by_groups(table, num_core_cols + col_idx, groups)

    @staticmethod
    def detect_groups_in_column0(table) -> list[tuple[int, int]]:
        """Phát hiện các khoảng hàng cùng nhóm dựa vào các ô gộp ở cột 0."""
        if not table.rows or len(table.rows) < 2:
            return []
        groups = []
        current_start = 1
        for r in range(2, len(table.rows)):
            is_same = (table.cell(r, 0)._tc == table.cell(r - 1, 0)._tc) or (not table.cell(r, 0).text.strip())
            if is_same:
                continue
            groups.append((current_start, r - 1))
            current_start = r
        groups.append((current_start, len(table.rows) - 1))
        return groups

    @staticmethod
    def merge_column_by_groups(table, col_idx: int, groups: list[tuple[int, int]]) -> None:
        """Gộp các ô trong một cột theo danh sách khoảng hàng đã phát hiện."""
        for start_row, end_row in groups:
            if end_row <= start_row:
                continue
            start_cell = table.cell(start_row, col_idx)
            end_cell = table.cell(end_row, col_idx)
            for r in range(start_row + 1, end_row + 1):
                table.cell(r, col_idx).text = ""
            start_cell.merge(end_cell)
            while len(start_cell.paragraphs) > 1 and not start_cell.paragraphs[-1].text.strip():
                p_el = start_cell.paragraphs[-1]._p
                p_el.getparent().remove(p_el)


class HorizontalColumnStrategy(CustomColumnStrategy):
    """Chiến lược mặc định: thêm các cột tùy biến theo chiều ngang vào bên phải bảng."""

    def can_apply(self, table, table_code: str | None) -> bool:
        return True

    def append(self, table, custom_columns, syllabus, object_ids, table_code=None, block_config=None) -> None:
        append_horizontal_custom_columns(table, custom_columns, syllabus, object_ids)
