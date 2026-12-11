"""Builder dựng bảng 4 tầng header, dòng tổng khởi tạo và độ rộng cột cho Kế hoạch giảng dạy."""
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from handlers.activity_utils import build_schedule_activity_specs
from handlers.docx_utils import get_or_add_xml


def style_schedule_cell(
    cell,
    align=WD_ALIGN_PARAGRAPH.CENTER,
    bold: bool = False,
    italic: bool = False,
) -> None:
    """Căn giữa dọc, căn ngang và định dạng font 9.5pt cho một ô lịch học."""
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    for p in cell.paragraphs:
        p.alignment = align
        for run in p.runs:
            run.font.size = Pt(9.5)
            if bold:
                run.bold = True
            if italic:
                run.italic = True


class ScheduleHeaderBuilder:
    """Xây dựng cấu trúc bảng, gộp ô tiêu đề 4 tầng và tính bề rộng cột lịch giảng dạy."""

    GROUP_TITLES = {
        "morning": "Lớp buổi sáng",
        "evening": "Lớp buổi tối",
        "practice": "Thực hành",
    }

    @classmethod
    def create_schedule_table(
        cls,
        doc: Document,
        group_key: str,
        activity_specs: list[dict] | None = None,
    ):
        """Tạo mới tiêu đề và bảng kế hoạch giảng dạy cho nhóm."""
        specs = activity_specs or build_schedule_activity_specs()
        p = doc.add_paragraph()
        p.add_run(cls.GROUP_TITLES.get(group_key, "Lớp buổi sáng")).bold = True

        total_cols = 5 + 2 * len(specs)
        table = doc.add_table(rows=5, cols=total_cols)
        table.style = "Table Grid"
        cls.setup_header_rows(table, specs)
        cls.setup_initial_total_row(table, len(specs))
        cls.apply_column_widths(table, specs)
        return table

    @classmethod
    def replace_table_in_place(cls, doc: Document, old_table, activity_specs: list[dict]):
        """Thay thế bảng cũ bằng bảng mới đúng số cột tại chỗ."""
        total_cols = 5 + 2 * len(activity_specs)
        new_table = doc.add_table(rows=5, cols=total_cols)
        new_table.style = "Table Grid"
        cls.setup_header_rows(new_table, activity_specs)
        cls.setup_initial_total_row(new_table, len(activity_specs))
        old_tbl_el = old_table._tbl
        old_tbl_el.addprevious(new_table._tbl)
        old_tbl_el.getparent().remove(old_tbl_el)
        return new_table

    @staticmethod
    def sync_activity_headers(table, activity_specs: list[dict]) -> None:
        """Đồng bộ nhãn tiêu đề các cột hoạt động dạy học."""
        if len(table.rows) < 2:
            return
        for idx, spec in enumerate(activity_specs):
            col_idx = 3 + 2 * idx
            if col_idx >= len(table.columns):
                continue
            table.cell(1, col_idx).text = spec["header_label"]

    @staticmethod
    def setup_initial_total_row(table, act_count: int = 3) -> None:
        """Khởi tạo dòng tổng cộng mặc định ở cuối bảng mới."""
        row_idx = 4
        table.cell(row_idx, 0).merge(table.cell(row_idx, 2))
        table.cell(row_idx, 0).text = "Tổng cộng/Total"
        for idx in range(act_count):
            table.cell(row_idx, 3 + 2 * idx).text = "x"
        table.cell(row_idx, 3 + 2 * act_count).text = "x"
        table.cell(row_idx, 4 + 2 * act_count).text = "x"
        for cell in table.rows[row_idx].cells:
            style_schedule_cell(cell, bold=True)

    @classmethod
    def setup_header_rows(cls, table, activity_specs: list[dict] | None = None) -> None:
        """Thiết lập gộp ô, văn bản và kiểu cho 4 dòng tiêu đề."""
        specs = activity_specs or build_schedule_activity_specs()
        cls.merge_header_cells(table, len(specs))
        cls.set_header_texts(table, specs)
        cls.style_header_cells(table)

    @staticmethod
    def merge_header_cells(table, act_count: int = 3) -> None:
        """Gộp các ô tiêu đề 4 tầng theo số lượng hoạt động."""
        assess_col = 3 + 2 * act_count
        mat_col = 4 + 2 * act_count
        table.cell(0, 0).merge(table.cell(2, 0))
        table.cell(0, 1).merge(table.cell(2, 1))
        table.cell(0, 2).merge(table.cell(2, 2))
        table.cell(0, assess_col).merge(table.cell(2, assess_col))
        table.cell(0, mat_col).merge(table.cell(2, mat_col))
        table.cell(0, 3).merge(table.cell(0, assess_col - 1))
        for idx in range(act_count):
            start_col = 3 + 2 * idx
            table.cell(1, start_col).merge(table.cell(1, start_col + 1))

    @staticmethod
    def set_header_texts(table, activity_specs: list[dict]) -> None:
        """Điền nhãn tiêu đề và số thứ tự cột cho phần đầu bảng."""
        act_count = len(activity_specs)
        assess_col = 3 + 2 * act_count
        mat_col = 4 + 2 * act_count
        table.cell(0, 0).text = "Tuần/buổi học\nWeek\nSection"
        table.cell(0, 1).text = "Nội dung\nContent"
        table.cell(0, 2).text = "CĐR môn học\nCLOs"
        table.cell(0, 3).text = "Hoạt động dạy và học/Teaching and learning"
        table.cell(0, assess_col).text = "Bài đánh giá\nStudent assessment"
        table.cell(0, mat_col).text = "Tài liệu chính và tài liệu tham khảo\nTextbooks and materials"

        r3_nums = ["(1)", "(2)", "(3)"]
        for idx, spec in enumerate(activity_specs):
            act_col = 3 + 2 * idx
            table.cell(1, act_col).text = spec["header_label"]
            table.cell(2, act_col).text = "Hoạt động\nActivity"
            table.cell(2, act_col + 1).text = "Số giờ\nPeriods"
            r3_nums.extend([f"({4 + idx})", ""])

        r3_nums.extend([f"({4 + act_count})", f"({5 + act_count})"])
        for col_idx, num in enumerate(r3_nums):
            table.cell(3, col_idx).text = num

    @staticmethod
    def style_header_cells(table) -> None:
        """Định dạng phông chữ, căn lề và lặp tiêu đề đầu trang."""
        for r in range(4):
            trPr = table.rows[r]._tr.get_or_add_trPr()
            get_or_add_xml(trPr, "tblHeader")
            for cell in table.rows[r].cells:
                style_schedule_cell(cell, bold=(r < 3), italic=(r >= 3))

    @staticmethod
    def build_col_twips(activity_specs: list[dict]) -> list[int]:
        """Tính danh sách độ rộng thô (twips) cho các cột bảng."""
        twips = [850, 2600, 900]
        for spec in activity_specs:
            act_w = 2000 if spec.get("category") == "offline" else 1800
            twips.extend([act_w, 650])
        twips.extend([1300, 1300])
        return twips

    @classmethod
    def apply_column_widths(
        cls,
        table,
        activity_specs: list[dict] | None = None,
        max_total_dxa: int = 14540,
    ) -> None:
        """Co giãn và áp dụng độ rộng cột gọn cho bảng lịch học."""
        specs = activity_specs or build_schedule_activity_specs()
        expected_cols = 5 + 2 * len(specs)
        if not getattr(table, "columns", None) or len(table.columns) != expected_cols:
            return
        raw_twips = cls.build_col_twips(specs)
        total_raw = sum(raw_twips)
        if total_raw > max_total_dxa:
            scale = max_total_dxa / total_raw
            col_twips = [max(350, int(w * scale)) for w in raw_twips]
        else:
            col_twips = raw_twips

        from handlers.docx_renderer.table_manager import TableManager
        col_widths_emu = [w * 635 for w in col_twips]
        table.autofit = False
        TableManager._apply_widths_to_cells(table, col_widths_emu)
        TableManager._apply_compact_table_layout(table, len(col_twips))
