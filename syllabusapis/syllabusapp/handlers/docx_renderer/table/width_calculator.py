"""Tính toán và áp dụng độ rộng cột OOXML cùng bố cục thu gọn cho bảng DOCX."""
import re
from lxml import etree
from docx.shared import Inches, Pt

from handlers.activity_utils import (
    build_schedule_activity_specs,
    resolve_template_schedule_activities,
)
from handlers.docx_utils import wtag

PRINTABLE_TABLE_WIDTH = Inches(6.48)
PRINTABLE_LANDSCAPE_TABLE_WIDTH = Inches(10.10)
COMPACT_COL_THRESHOLD = 12
ULTRA_COMPACT_COL_THRESHOLD = 14
SCHEDULE_TABLE_CODES = {"teaching_sessions", "teaching_schedule"}


class TableWidthCalculator:
    """Tính trọng số, phân bổ bề rộng dxa (có xét gridSpan) và thu gọn bảng nhiều cột."""

    PRINTABLE_TABLE_WIDTH = PRINTABLE_TABLE_WIDTH
    PRINTABLE_LANDSCAPE_TABLE_WIDTH = PRINTABLE_LANDSCAPE_TABLE_WIDTH

    @staticmethod
    def build_dynamic_schedule_maps(block_config: dict | None = None):
        """Xây dựng trọng số cột, bản đồ khóa và tọa độ tiêu đề lịch học."""
        raw_acts = resolve_template_schedule_activities(block_config=block_config)
        specs = build_schedule_activity_specs(raw_acts)
        weights = [850, 2600, 900]
        key_map = {"col_session": 0, "col_content": 1, "col_clo": 2}
        coords = {"col_session": (0, 0), "col_content": (0, 1), "col_clo": (0, 2)}

        for idx, spec in enumerate(specs):
            act_col = 3 + 2 * idx
            hrs_col = 4 + 2 * idx
            act_w = 2000 if spec.get("category") == "offline" else 1800
            weights.extend([act_w, 650])
            key_map[spec["act_key"]] = act_col
            key_map[spec["hrs_key"]] = hrs_col
            coords[spec["act_key"]] = (2, act_col)
            coords[spec["hrs_key"]] = (2, hrs_col)

        assess_col = 3 + 2 * len(specs)
        mat_col = 4 + 2 * len(specs)
        weights.extend([1300, 1300])
        key_map["col_assessment"] = assess_col
        key_map["col_material"] = mat_col
        coords["col_assessment"] = (0, assess_col)
        coords["col_material"] = (0, mat_col)
        return weights, key_map, coords

    @classmethod
    def apply_column_width(
        cls,
        table,
        formula: str | None = None,
        table_code: str | None = None,
        block_config: dict | None = None,
        is_landscape: bool | None = None,
        printable_width: int | None = None,
    ) -> None:
        """Tính toán và áp dụng độ rộng cột cố định vừa vùng in cho bảng."""
        if not getattr(table, "columns", None) or len(table.columns) == 0:
            return
        col_count = len(table.columns)
        is_schedule = table_code in SCHEDULE_TABLE_CODES
        use_landscape = is_landscape if is_landscape is not None else (is_schedule or col_count >= 10)
        target_width = printable_width or (
            cls.PRINTABLE_LANDSCAPE_TABLE_WIDTH if use_landscape else cls.PRINTABLE_TABLE_WIDTH
        )
        weights = cls.resolve_weights(formula, col_count, is_schedule, block_config=block_config)

        if not weights:
            col_width = int(target_width / col_count)
            col_widths = [col_width] * col_count
        else:
            total_w = sum(weights)
            col_widths = [int(target_width * (w / total_w)) for w in weights]

        table.autofit = False
        cls.apply_widths_to_cells(table, col_widths)
        cls.apply_compact_table_layout(table, col_count)

    @classmethod
    def resolve_weights(
        cls,
        formula: str | None,
        col_count: int,
        is_schedule: bool,
        block_config: dict | None = None,
    ) -> list[float] | None:
        """Phân tích trọng số cột từ công thức hoặc cấu hình lịch giảng dạy."""
        if formula and isinstance(formula, str):
            tokens = re.findall(r"\d+(?:\.\d+)?", formula)
            parsed = [float(t) for t in tokens if float(t) > 0]
            if len(parsed) == col_count and sum(parsed) > 0:
                return parsed
            if 0 < len(parsed) < col_count:
                extra = 1.2 if is_schedule else (sum(parsed) / len(parsed))
                parsed.extend([extra] * (col_count - len(parsed)))
                return parsed
            if len(parsed) > col_count > 0:
                return parsed[:col_count]
        if is_schedule:
            base, _, _ = cls.build_dynamic_schedule_maps(block_config)
            if col_count > len(base):
                base.extend([1200] * (col_count - len(base)))
            return base[:col_count]
        return None

    @staticmethod
    def set_table_grid_and_width(table, dxa_widths: list[int]) -> None:
        """Ghi tổng bề rộng, kiểu layout cố định và tblGrid vào XML bảng."""
        tbl = table._tbl
        tbl_pr = tbl.tblPr
        if tbl_pr is None:
            tbl_pr = etree.Element(wtag("tblPr"))
            tbl.insert(0, tbl_pr)

        tbl_w = tbl_pr.find(wtag("tblW"))
        if tbl_w is None:
            tbl_w = etree.SubElement(tbl_pr, wtag("tblW"))
        tbl_w.set(wtag("w"), str(sum(dxa_widths)))
        tbl_w.set(wtag("type"), "dxa")

        tbl_layout = tbl_pr.find(wtag("tblLayout"))
        if tbl_layout is None:
            tbl_layout = etree.SubElement(tbl_pr, wtag("tblLayout"))
        tbl_layout.set(wtag("type"), "fixed")

        tbl_grid = tbl.find(wtag("tblGrid"))
        if tbl_grid is None:
            tbl_grid = etree.Element(wtag("tblGrid"))
            tbl.insert(1, tbl_grid)
        tbl_grid.clear()
        for w in dxa_widths:
            gc = etree.SubElement(tbl_grid, wtag("gridCol"))
            gc.set(wtag("w"), str(w))

    @classmethod
    def apply_widths_to_cells(cls, table, col_widths: list) -> None:
        """Áp dụng độ rộng dxa cho từng ô bảng có xét đến thuộc tính gridSpan."""
        dxa_widths = [max(300, int(int(w) / 635)) for w in col_widths]
        cls.set_table_grid_and_width(table, dxa_widths)

        for tr in table._tbl.findall(wtag("tr")):
            col_cursor = 0
            for tc in tr.findall(wtag("tc")):
                tc_pr = tc.find(wtag("tcPr"))
                if tc_pr is None:
                    tc_pr = etree.Element(wtag("tcPr"))
                    tc.insert(0, tc_pr)
                grid_span_el = tc_pr.find(wtag("gridSpan"))
                span = int(grid_span_el.get(wtag("val"), "1")) if grid_span_el is not None else 1
                span_end = min(col_cursor + span, len(dxa_widths))
                span_dxa = sum(dxa_widths[col_cursor:span_end]) if col_cursor < len(dxa_widths) else 300
                tc_w = tc_pr.find(wtag("tcW"))
                if tc_w is None:
                    tc_w = etree.SubElement(tc_pr, wtag("tcW"))
                tc_w.set(wtag("w"), str(span_dxa))
                tc_w.set(wtag("type"), "dxa")
                col_cursor += span

    @staticmethod
    def cap_cell_font_size(cell, max_pt) -> None:
        """Giới hạn cỡ chữ tối đa cho toàn bộ run trong một ô bảng."""
        for p in cell.paragraphs:
            for run in p.runs:
                if run.font.size is None or run.font.size > max_pt:
                    run.font.size = max_pt

    @classmethod
    def apply_compact_table_layout(cls, table, col_count: int) -> None:
        """Thu gọn padding ô và cỡ chữ khi bảng có số lượng cột lớn."""
        if col_count < COMPACT_COL_THRESHOLD:
            return
        lr_margin = 45 if col_count >= ULTRA_COMPACT_COL_THRESHOLD else 60
        tb_margin = 35 if col_count >= ULTRA_COMPACT_COL_THRESHOLD else 45
        tbl_pr = table._tbl.tblPr
        if tbl_pr is not None:
            cell_mar = tbl_pr.find(wtag("tblCellMar"))
            if cell_mar is None:
                cell_mar = etree.SubElement(tbl_pr, wtag("tblCellMar"))
            cell_mar.clear()
            for side, val in (("top", tb_margin), ("bottom", tb_margin), ("left", lr_margin), ("right", lr_margin)):
                el = etree.SubElement(cell_mar, wtag(side))
                el.set(wtag("w"), str(val))
                el.set(wtag("type"), "dxa")

        max_pt = Pt(8.5) if col_count >= ULTRA_COMPACT_COL_THRESHOLD else Pt(9.0)
        visited = set()
        for row in table.rows:
            for cell in row.cells:
                if cell._tc in visited:
                    continue
                visited.add(cell._tc)
                cls.cap_cell_font_size(cell, max_pt)
