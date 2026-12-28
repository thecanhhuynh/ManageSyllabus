class ReferenceCode:
    CREDIT = "credit"
    LECTURER_INFO = "lecturer_info"
    REQUIREMENT_SUBJECT = "requirement_subject"
    OBJECTIVE_OUTCOMES = "objective_outcomes"
    COURSE_LEARNING_OUTCOMES = "course_learning_outcomes"
    CLO_PLO_MATRIX = "clo_plo_matrix"
    LEARNING_MATERIAL = "learning_material"
    ASSESSMENT_METHOD = "assessment_method"
    TEACHING_SESSIONS = "teaching_sessions"


TEACHING_SESSIONS_CODE = ReferenceCode.TEACHING_SESSIONS

DEFAULT_SCHEDULE_ACTIVITIES = [
    {"id": 3, "name": "Tự học (Self-study)"},
    {"id": 1, "name": "Hoạt động trên lớp (Offline)"},
    {"id": 2, "name": "Hoạt động trực tuyến (Online)"},
]

STANDARD_COLUMN_KEYS = {
    "self_study": ("col_self_act", "col_self_hrs"),
    "offline": ("col_ftf_act", "col_ftf_hrs"),
    "online": ("col_online_act", "col_online_hrs"),
}


def classify_activity_category(type_name: str = "", type_code: str = "") -> str:
    code = (type_code or "").strip().lower()
    if code in {"self_study", "self"}:
        return "self_study"
    if code == "online":
        return "online"
    if code in {"offline", "ftf", "direct"}:
        return "offline"

    name = (type_name or "").strip().lower()
    if "tự học" in name or "self" in name:
        return "self_study"
    if "trực tuyến" in name or "online" in name:
        return "online"
    if any(kw in name for kw in ("trực tiếp", "trên lớp", "offline", "ftf")):
        return "offline"
    return ""


def normalize_activity_types_config(raw_list) -> list[dict]:
    if not isinstance(raw_list, list):
        return []
    normalized = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        normalized.append({"id": item.get("id"), "name": name})
    return normalized


def get_default_schedule_activities() -> list[dict]:
    return [dict(item) for item in DEFAULT_SCHEDULE_ACTIVITIES]


def _find_schedule_block_on_template(template):
    if not template:
        return None
    try:
        blocks = template.blocks.filter(is_active=True)
        for blk in blocks:
            cfg = blk.config or {}
            code = (cfg.get("table_code") or cfg.get("code") or blk.code or "").lower()
            if code == TEACHING_SESSIONS_CODE:
                return blk
    except Exception:
        return None
    return None


def resolve_template_schedule_activities(
    template=None,
    block_config: dict | None = None,
) -> list[dict]:
    if isinstance(block_config, dict) and "activity_types" in block_config:
        configured = normalize_activity_types_config(block_config.get("activity_types"))
        if configured:
            return configured

    schedule_block = _find_schedule_block_on_template(template)
    if schedule_block and isinstance(schedule_block.config, dict):
        configured = normalize_activity_types_config(
            schedule_block.config.get("activity_types")
        )
        if configured:
            return configured

    return get_default_schedule_activities()


def build_schedule_activity_specs(activity_types: list[dict] | None = None) -> list[dict]:
    items = normalize_activity_types_config(activity_types)
    if not items:
        items = get_default_schedule_activities()

    used_categories = set()
    specs = []
    for idx, item in enumerate(items):
        name = item["name"]
        raw_id = item.get("id")
        category = classify_activity_category(name)
        use_std_key = bool(category in STANDARD_COLUMN_KEYS and category not in used_categories)
        if use_std_key:
            used_categories.add(category)
            act_key, hrs_key = STANDARD_COLUMN_KEYS[category]
        else:
            suffix = raw_id if raw_id is not None else idx
            act_key, hrs_key = f"col_act_{suffix}", f"col_hrs_{suffix}"

        specs.append({
            "id": raw_id,
            "name": name,
            "category": category,
            "header_label": name,
            "act_key": act_key,
            "hrs_key": hrs_key,
        })
    return specs


def _matches_target_activity(act: dict, target) -> bool:
    type_obj = act.get("activity_type") if isinstance(act.get("activity_type"), dict) else {}
    act_name = str(act.get("name") or type_obj.get("name") or act.get("type_name") or "").strip()
    target_str = str(target or "").strip().lower()
    if not target_str:
        return False
    if act_name.lower() == target_str:
        return True
    if target_str in {"self_study", "offline", "online"}:
        type_code = act.get("type_code") or type_obj.get("code") or ""
        return classify_activity_category(act_name, type_code) == target_str
    return False


def _extract_from_activity_list(acts: list, target) -> tuple[bool, str, float]:
    contents = []
    total_hours = 0.0
    matched = False
    for act in acts:
        if not isinstance(act, dict) or not _matches_target_activity(act, target):
            continue
        matched = True
        raw_text = act.get("content") if act.get("content") is not None else act.get("activity")
        text = (raw_text or "").strip()
        if text:
            contents.append(text)
        total_hours += float(act.get("hours") or 0)
    return matched, "\n".join(contents), total_hours


def extract_session_activity(
    session_item: dict,
    target,
    fallback_category: str = "",
) -> tuple[str, float]:
    if not isinstance(session_item, dict):
        return "", 0.0

    acts = session_item.get("session_activities")
    if acts is None:
        acts = session_item.get("activities")

    if isinstance(acts, list) and len(acts) > 0:
        matched, text, hrs = _extract_from_activity_list(acts, target)
        if matched:
            return text, hrs
        if fallback_category:
            _, fb_text, fb_hrs = _extract_from_activity_list(acts, fallback_category)
            return fb_text, fb_hrs
        return "", 0.0

    legacy_key = (
        target
        if isinstance(target, str) and target in {"self_study", "offline", "online"}
        else fallback_category
    )
    if legacy_key in {"self_study", "offline", "online"}:
        legacy_text = (session_item.get(f"{legacy_key}_activity") or "").strip()
        legacy_hours = float(session_item.get(f"{legacy_key}_hours") or 0)
        return legacy_text, legacy_hours

    return "", 0.0
