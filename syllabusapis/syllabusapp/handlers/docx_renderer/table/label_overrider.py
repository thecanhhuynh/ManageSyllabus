import re
from handlers.activity_utils import TEACHING_SESSIONS_CODE

from .width_calculator import TableWidthCalculator


class TableLabelOverrider:

    COLUMN_KEY_PATTERNS = {
        "credit": {
            "credit_total": ["tổng", "total"],
            "number_theory": ["lý thuyết", "theory"],
            "number_practice": ["thực hành", "practice"],
            "hour_self_study": ["tự học", "self"],
        },
        "requirement_subject": {
            "col_index": ["stt", "no."],
            "col_name": ["môn học điều kiện", "requirements"],
            "col_code": ["mã môn", "code"],
        },
        "objective_outcomes": {
            "col_objective": ["mục tiêu", "objective"],
            "col_content": ["mô tả", "content", "nội dung"],
            "col_plo": ["plo", "cđr ctđt"],
        },
        "course_learning_outcomes": {
            "col_co": ["mục tiêu", "co"],
            "col_clo": ["cđr môn học", "clo"],
            "col_content": ["nội dung", "content", "mô tả", "description"],
        },
        "learning_material": {
            "col_index": ["stt", "no."],
            "col_name": ["tên tài liệu", "title"],
            "col_author": ["tác giả", "author"],
            "col_type": ["loại", "type"],
        },
        "assessment_method": {
            "col_type": ["thành phần đánh giá", "loại đánh giá", "type"],
            "col_method": ["bài đánh giá", "hình thức", "method", "assessment methods"],
            "col_time": ["thời điểm", "time"],
            "col_clo": ["cđr môn học", "clo"],
            "col_weight": ["tỷ lệ", "tỉ lệ", "weight", "%"],
        },
        "assessment_methods": {
            "col_type": ["thành phần đánh giá", "loại đánh giá", "type"],
            "col_method": ["bài đánh giá", "hình thức", "method", "assessment methods"],
            "col_time": ["thời điểm", "time"],
            "col_clo": ["cđr môn học", "clo"],
            "col_weight": ["tỷ lệ", "tỉ lệ", "weight", "%"],
        },
    }

    TABLE_COLUMN_KEY_MAP = {
        "credit": {"credit_total": 0, "number_theory": 1, "number_practice": 2, "hour_self_study": 3},
        "requirement_subject": {"col_index": 0, "col_name": 1, "col_code": 2},
        "objective_outcomes": {"col_objective": 0, "col_content": 1, "col_plo": 2},
        "course_learning_outcomes": {"col_co": 0, "col_clo": 1, "col_content": 2},
        "learning_material": {"col_index": 0, "col_name": 1, "col_author": 2, "col_type": 3},
        "assessment_method": {"col_type": 0, "col_method": 1, "col_time": 2, "col_clo": 3, "col_weight": 4},
        "assessment_methods": {"col_type": 0, "col_method": 1, "col_time": 2, "col_clo": 3, "col_weight": 4},
    }

    KV_KEY_PATTERNS = {
        "lecturer_info": {
            "faculty": ["khoa", "bộ môn", "faculty"],
            "lecturer": ["giảng viên", "academics", "lecturer"],
            "email": ["email"],
            "room": ["phòng", "room"],
        }
    }

    @classmethod
    def apply(
        cls,
        table,
        table_code: str,
        label_overrides: dict,
        is_key_value: bool,
        block_config: dict | None = None,
    ) -> None:
        if not table or not getattr(table, "rows", None) or not table.rows:
            return
        if not label_overrides or not isinstance(label_overrides, dict):
            return
        if is_key_value:
            cls.apply_kv_label_overrides(table, table_code, label_overrides)
            return
        cls.apply_grid_label_overrides(table, table_code, label_overrides, block_config=block_config)

    @staticmethod
    def _is_matrix_or_legend_table(table) -> bool:
        if not getattr(table, "rows", None) or not table.rows:
            return False
        cells = [c.text.strip().lower() for c in table.rows[0].cells]
        if not cells:
            return False
        if "không đáp ứng" in cells[0]:
            return True
        return len(cells) > 1 and "clos" in cells[0] and any("plo" in c for c in cells[1:])

    @classmethod
    def apply_grid_label_overrides(
        cls,
        table,
        table_code: str,
        label_overrides: dict,
        block_config: dict | None = None,
    ) -> None:
        overrides = (label_overrides or {}).get(table_code, {})
        if not overrides or not table.rows:
            return
        if cls._is_matrix_or_legend_table(table):
            return

        key_map = cls.TABLE_COLUMN_KEY_MAP.get(table_code, {})
        if table_code == TEACHING_SESSIONS_CODE:
            _, dyn_key_map, dyn_coords = TableWidthCalculator.build_dynamic_schedule_maps(block_config)
            for key, (r, c) in dyn_coords.items():
                if key in overrides and r < len(table.rows) and c < len(table.columns):
                    cls.update_cell_text(table.cell(r, c), str(overrides[key]))
            merged_map = {**key_map, **dyn_key_map}
            for key, val in overrides.items():
                if key.startswith("custom_") and key in merged_map:
                    c_idx = merged_map[key]
                    if c_idx < len(table.columns):
                        cls.update_cell_text(table.cell(0, c_idx), str(val))
            return

        col_patterns = cls.COLUMN_KEY_PATTERNS.get(table_code, {})
        for col_idx, cell in enumerate(table.rows[0].cells):
            key = (
                cls.match_header_key(cell.text, col_patterns)
                or cls.get_key_by_index(key_map, col_idx)
                or f"col_{col_idx}"
            )
            if not key or key not in overrides:
                continue
            cls.update_cell_text(cell, str(overrides[key]))

    @classmethod
    def apply_kv_label_overrides(cls, table, table_code: str, label_overrides: dict) -> None:
        overrides = (label_overrides or {}).get(table_code, {})
        patterns = cls.KV_KEY_PATTERNS.get(table_code, {})
        if not overrides or not patterns:
            return
        for row in table.rows:
            if not row.cells:
                continue
            cell_label = row.cells[0]
            matched_key = cls.match_header_key(cell_label.text, patterns)
            if not matched_key or matched_key not in overrides:
                continue
            cls.update_cell_text(cell_label, str(overrides[matched_key]))

    @staticmethod
    def _matches_keyword(text_lower: str, keyword: str) -> bool:
        kw = keyword.strip().lower()
        if not kw:
            return False
        if not any(ch.isalnum() for ch in kw):
            return kw in text_lower
        pattern = rf"(?<!\w){re.escape(kw)}(?!\w)"
        return bool(re.search(pattern, text_lower))

    @classmethod
    def match_header_key(cls, text: str, patterns: dict) -> str | None:
        text_lower = (text or "").strip().lower()
        if not text_lower:
            return None
        for key, keywords in patterns.items():
            if any(cls._matches_keyword(text_lower, kw) for kw in keywords):
                return key
        return None

    @staticmethod
    def get_key_by_index(key_map: dict, index: int) -> str | None:
        if not key_map:
            return None
        for k, idx in key_map.items():
            if idx == index:
                return k
        return None

    @staticmethod
    def update_cell_text(cell, new_text: str) -> None:
        if not cell.paragraphs:
            cell.text = new_text
            return
        p = cell.paragraphs[0]
        if not p.runs:
            p.text = new_text
            return
        p.runs[0].text = new_text
        for r in p.runs[1:]:
            r.text = ""
