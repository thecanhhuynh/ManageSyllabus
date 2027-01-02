def _expand_schedule_group(item: dict) -> list[dict]:
    sessions = item.get("teaching_sessions")
    if not isinstance(sessions, list):
        return [item]
    group_obj = item.get("schedule_group")
    expanded = []
    for session in sessions:
        if not isinstance(session, dict):
            continue
        session_copy = dict(session)
        if group_obj and "schedule_group" not in session_copy:
            session_copy["schedule_group"] = group_obj
        expanded.append(session_copy)
    return expanded


def flatten_schedule_items(items: list) -> list[dict]:
    """Làm phẳng danh sách nhóm kế hoạch giảng dạy thành danh sách buổi học phẳng."""
    if not isinstance(items, list):
        return []
    flat_items = []
    for item in items:
        if not isinstance(item, dict):
            continue
        flat_items.extend(_expand_schedule_group(item))
    return flat_items


def _resolve_clo_entry(
    clo, idx: int, lookup: dict[str, int]
) -> tuple[int | None, str]:
    if isinstance(clo, dict):
        clo_id = clo.get("id")
        if clo_id is not None and str(clo_id) in lookup:
            num = lookup[str(clo_id)]
            return num, f"CLO{num}"
        val = clo.get("position") or clo.get("name") or clo.get("code")
        if val is not None and str(val).strip():
            return None, str(val).strip()
        return None, str(idx + 1)
    if isinstance(clo, (int, str)):
        raw = str(clo).strip()
        if raw in lookup:
            num = lookup[raw]
            return num, f"CLO{num}"
        return None, raw
    return None, ""


def format_schedule_clos(
    clos, clo_index_map: dict[str, int] | None = None
) -> str:
    """Chuyển danh sách CLO của một buổi học thành chuỗi hiển thị nhiều dòng."""
    if not clos:
        return ""
    if isinstance(clos, str):
        return clos
    lookup = clo_index_map or {}
    mapped: list[tuple[int, str]] = []
    unmapped: list[str] = []
    for idx, clo in enumerate(clos):
        order_num, label = _resolve_clo_entry(clo, idx, lookup)
        if not label:
            continue
        if order_num is not None:
            if not any(existing_num == order_num for existing_num, _ in mapped):
                mapped.append((order_num, label))
        elif label not in unmapped:
            unmapped.append(label)
    mapped.sort(key=lambda pair: pair[0])
    return "\n".join([label for _, label in mapped] + unmapped)


def format_schedule_assessments(assessments) -> str:
    """Chuyển danh sách bài đánh giá của một buổi học thành chuỗi hiển thị nhiều dòng."""
    if not assessments:
        return ""
    if isinstance(assessments, str):
        return assessments
    parts = []
    for item in assessments:
        if isinstance(item, dict):
            name = (
                item.get("name")
                or item.get("code")
                or (f"A{item.get('id')}" if item.get("id") else "")
            )
            if name:
                parts.append(name.strip())
        elif isinstance(item, str):
            parts.append(item.strip())
    return "\n".join(parts)


def _resolve_material_token(item, idx: int, index_map: dict[str, int] | None) -> str:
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


def format_schedule_materials(
    materials, material_index_map: dict[str, int] | None = None
) -> str:
    """Chuyển danh sách tài liệu học tập của một buổi học thành chuỗi ký hiệu [1][2]."""
    if not materials:
        return ""
    if isinstance(materials, str):
        return materials
    parts = []
    for idx, item in enumerate(materials):
        if not isinstance(item, (dict, int, str)):
            continue
        token = _resolve_material_token(item, idx, material_index_map)
        if token not in parts:
            parts.append(token)
    return "".join(parts)


def detect_schedule_header_count(table, default: int = 1) -> int:
    """Xác định số dòng tiêu đề bảng Kế hoạch giảng dạy dựa vào dòng đánh số (1)."""
    for idx, row in enumerate(table.rows):
        cell_0_text = row.cells[0].text.strip() if row.cells else ""
        if "(1)" in cell_0_text:
            return idx + 1
    return default


def has_schedule_total_row(table, min_rows: int = 2) -> bool:
    """Kiểm tra dòng cuối cùng của bảng lịch giảng dạy có phải dòng Tổng cộng hay không."""
    if len(table.rows) < min_rows:
        return False
    last_text = table.rows[-1].cells[0].text.strip().lower() if table.rows[-1].cells else ""
    return "tổng cộng" in last_text or "total" in last_text


def build_schedule_col_twips(activity_specs: list[dict]) -> list[int]:
    twips = [800, 2400, 850]
    for spec in activity_specs:
        act_w = 1850 if spec.get("category") == "offline" else 1700
        twips.extend([act_w, 650])
    twips.extend([1750, 1250])
    return twips
