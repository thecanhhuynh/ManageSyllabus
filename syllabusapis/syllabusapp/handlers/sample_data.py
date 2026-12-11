"""Tải và chuẩn hóa dữ liệu đề cương mẫu (sample_syllabus.json) cho preview độc lập với DB."""
import copy
import json
import re
from functools import lru_cache
from pathlib import Path

from handlers.data_mapper import SyllabusDataMapper

SAMPLE_JSON_PATH = Path(__file__).resolve().with_name("sample_syllabus.json")

_REFERENCE_ALIASES = {
    "teaching_schedule": "teaching_sessions",
    "objectives_and_outcomes": "objective_outcomes",
    "clo_plo_matrix": "course_learning_outcomes",
}

_TEMPLATE_VAR_RE = re.compile(r"\{\{\s*([^}:]+?)\s*\}\}")


@lru_cache(maxsize=1)
def _read_sample_json_cached() -> dict:
    """Đọc và cache nội dung tệp JSON đề cương mẫu."""
    with SAMPLE_JSON_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_sample_syllabus_json() -> dict:
    """Trả về bản sao mới của JSON đề cương mẫu."""
    return copy.deepcopy(_read_sample_json_cached())


def extract_sample_sub_sections_map(sample_json: dict) -> dict[str, dict]:
    """Trích xuất dictionary sub_section không trùng lặp theo code từ JSON mẫu."""
    sub_map: dict[str, dict] = {}
    for main_sec in sample_json.get("main_sections") or []:
        for sub in main_sec.get("sub_sections") or []:
            if not isinstance(sub, dict):
                continue
            code = (sub.get("code") or "").strip()
            if code and code not in sub_map:
                sub_map[code] = copy.deepcopy(sub)

    for alias, target in _REFERENCE_ALIASES.items():
        if alias not in sub_map and target in sub_map:
            sub_map[alias] = copy.deepcopy(sub_map[target])
    return sub_map


def _resolve_selection_sample_text(block, sample_defaults: dict) -> str:
    """Lấy chuỗi giá trị mẫu cho block kiểu lựa chọn (selection)."""
    cfg = getattr(block, "config", None) or {}
    group_id = cfg.get("attribute_group_id")
    if group_id:
        try:
            from syllabuses.models import AttributeValue
            names = list(
                AttributeValue.objects.filter(attribute_group_id=group_id)
                .values_list("name_value", flat=True)[:3]
            )
            if names:
                return ", ".join(n.strip() for n in names if n and n.strip())
        except Exception:
            pass

    sel_default = sample_defaults.get("selection") or {}
    selected = sel_default.get("selected_values") or []
    names = [s.get("name_value", "").strip() for s in selected if s.get("name_value")]
    return ", ".join(names) or "Lựa chọn mẫu 1, Lựa chọn mẫu 2"


def _assign_placeholder_keys(block, data_ctx: dict, sample_value: str) -> None:
    """Gán giá trị mẫu mặc định cho các khóa placeholder của block."""
    cfg = getattr(block, "config", None) or {}
    raw_code = (cfg.get("code") or getattr(block, "code", "") or "").strip()
    if raw_code:
        for variant in (raw_code, raw_code.lower(), raw_code.upper()):
            data_ctx.setdefault(variant, sample_value)

    xml_tpl = getattr(block, "xml_template", "") or ""
    for match in _TEMPLATE_VAR_RE.findall(xml_tpl):
        key = match.strip()
        if not key or key.upper().startswith(("LABEL:", "REF:", "TABLE:")):
            continue
        for variant in (key, key.lower(), key.upper()):
            data_ctx.setdefault(variant, sample_value)


def _apply_block_sample_fallback(
    block,
    data_ctx: dict,
    sub_sections_map: dict,
    sample_defaults: dict,
) -> None:
    """Bổ sung dữ liệu mẫu dự phòng cho block text hoặc selection."""
    if not block:
        return
    block_type = (getattr(block, "block_type", "") or "").strip().lower()
    if block_type == "text":
        text_val = sample_defaults.get("text") or "Nội dung văn bản mẫu."
        _assign_placeholder_keys(block, data_ctx, text_val)
        return

    if block_type == "selection":
        sel_val = _resolve_selection_sample_text(block, sample_defaults)
        _assign_placeholder_keys(block, data_ctx, sel_val)


def fill_sample_table_cells(schema: dict, sample_json: dict | None = None) -> dict:
    """Điền giá trị mẫu vào các ô trống của custom table khi preview không gắn đề cương."""
    if not isinstance(schema, dict):
        return schema
    filled = copy.deepcopy(schema)
    cols = filled.get("columns") or []
    rows = filled.get("rows") or []
    if not cols or not rows:
        return filled

    sample = sample_json or load_sample_syllabus_json()
    default_tbl = (sample.get("sample_defaults") or {}).get("table") or {}
    sample_rows = default_tbl.get("rows") or []

    for r_idx, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        ref_row = sample_rows[r_idx % len(sample_rows)] if sample_rows else {}
        for c_idx, col in enumerate(cols):
            field = col.get("field") or col.get("id") or f"c_{c_idx + 1}"
            if row.get(field) not in (None, ""):
                continue
            row[field] = ref_row.get(field) or f"Dữ liệu mẫu {r_idx + 1}.{c_idx + 1}"
    return filled


def get_default_sample_table_schema(sample_json: dict | None = None) -> dict | None:
    """Trả về table_schema mẫu cho block table mới chưa có schema."""
    sample = sample_json or load_sample_syllabus_json()
    default_tbl = (sample.get("sample_defaults") or {}).get("table")
    return copy.deepcopy(default_tbl) if isinstance(default_tbl, dict) else None


def build_sample_context(blocks=None) -> tuple[dict, dict]:
    """Tạo (data_context, sub_sections_map) hoàn chỉnh từ JSON mẫu, độc lập với DB Syllabus."""
    sample_json = load_sample_syllabus_json()
    data_ctx = SyllabusDataMapper(sample_json).build()
    sub_sections_map = extract_sample_sub_sections_map(sample_json)
    sample_defaults = sample_json.get("sample_defaults") or {}

    for block in (blocks or []):
        _apply_block_sample_fallback(block, data_ctx, sub_sections_map, sample_defaults)

    return data_ctx, sub_sections_map
