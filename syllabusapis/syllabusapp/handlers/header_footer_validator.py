import re


def validate_date_line(text: str) -> tuple[bool, str]:
    if not text or not text.strip():
        return True, ""

    trimmed = text.strip()
    if trimmed.count("{") != trimmed.count("}"):
        return False, "Cấu trúc ngoặc nhọn '{ }' của các thẻ không hợp lệ (thừa hoặc thiếu dấu ngoặc)."

    tags = re.findall(r"\{[^}]*\}", trimmed)
    valid_pattern = re.compile(r"^\{(DD|MM|YYYY)\}$", re.IGNORECASE)
    for t in tags:
        if not valid_pattern.match(t):
            return False, f"Thẻ '{t}' không đúng định dạng. Chỉ chấp nhận các thẻ {{DD}}, {{MM}}, {{YYYY}}."

    missing = []
    if not re.search(r"\{DD\}", trimmed, re.IGNORECASE):
        missing.append("{DD}")
    if not re.search(r"\{MM\}", trimmed, re.IGNORECASE):
        missing.append("{MM}")
    if not re.search(r"\{YYYY\}", trimmed, re.IGNORECASE):
        missing.append("{YYYY}")

    if missing:
        return False, f"Dòng ngày tháng ban hành phải chứa đủ 3 mốc: {{DD}}, {{MM}}, {{YYYY}}. Đang thiếu: {', '.join(missing)}."

    for token in ["DD", "MM", "YYYY"]:
        count = len(re.findall(rf"\{{{token}\}}", trimmed, re.IGNORECASE))
        if count > 1:
            return False, f"Mỗi thẻ {{{token}}} chỉ được xuất hiện 1 lần trong câu."

    return True, ""


VALID_PAGE_NUMBER_POSITIONS = {"header", "footer"}
VALID_PAGE_NUMBER_ALIGNMENTS = {"left", "center", "right"}
VALID_PAGE_NUMBER_FORMATS = {"plain", "page_of_total"}
VALID_SIGNATURE_BORDER_STYLES = {"none", "dashed", "solid"}


def _validate_page_number_config(pn_cfg) -> tuple[bool, str]:
    if pn_cfg is None:
        return True, ""
    if not isinstance(pn_cfg, dict):
        return False, "Cấu hình số trang không hợp lệ."

    pos = pn_cfg.get("position")
    if pos is not None and str(pos).strip().lower() not in VALID_PAGE_NUMBER_POSITIONS:
        return False, "Vị trí số trang chỉ chấp nhận 'header' hoặc 'footer'."

    align = pn_cfg.get("alignment")
    if align is not None and str(align).strip().lower() not in VALID_PAGE_NUMBER_ALIGNMENTS:
        return False, "Căn lề số trang chỉ chấp nhận 'left', 'center' hoặc 'right'."

    fmt = pn_cfg.get("format")
    if fmt is not None and str(fmt).strip().lower() not in VALID_PAGE_NUMBER_FORMATS:
        return False, "Định dạng số trang chỉ chấp nhận 'plain' hoặc 'page_of_total'."

    for flag in ("enabled", "hide_on_first_page"):
        val = pn_cfg.get(flag)
        if val is not None and not isinstance(val, bool):
            return False, f"Thuộc tính số trang '{flag}' phải là kiểu boolean."
    return True, ""


def _validate_divider_line_config(divider_cfg) -> tuple[bool, str]:
    if divider_cfg is None:
        return True, ""
    if not isinstance(divider_cfg, dict):
        return False, "Cấu hình đường kẻ ngang tiêu đề không hợp lệ."

    enabled = divider_cfg.get("enabled")
    if enabled is not None and not isinstance(enabled, bool):
        return False, "Thuộc tính 'enabled' của đường kẻ ngang phải là kiểu boolean."

    width_pct = divider_cfg.get("width_percent")
    if width_pct is not None:
        try:
            if not (10 <= float(width_pct) <= 100):
                return False, "Độ rộng đường kẻ ngang phải nằm trong khoảng 10% đến 100%."
        except (TypeError, ValueError):
            return False, "Độ rộng đường kẻ ngang phải là số hợp lệ."

    size_pt = divider_cfg.get("size_pt")
    if size_pt is not None:
        try:
            if not (0.25 <= float(size_pt) <= 3.0):
                return False, "Độ dày đường kẻ ngang phải nằm trong khoảng 0.25pt đến 3.0pt."
        except (TypeError, ValueError):
            return False, "Độ dày đường kẻ ngang phải là số hợp lệ."

    for key, max_v in (("space_before_pt", 36), ("space_after_pt", 48)):
        val = divider_cfg.get(key)
        if val is None:
            continue
        try:
            if not (0 <= float(val) <= max_v):
                return False, f"Khoảng cách '{key}' của đường kẻ ngang không hợp lệ (0–{max_v}pt)."
        except (TypeError, ValueError):
            return False, f"Khoảng cách '{key}' của đường kẻ ngang phải là số hợp lệ."
    return True, ""


def validate_header_footer_config(hf_data: dict) -> tuple[bool, str]:
    if not isinstance(hf_data, dict):
        return False, "Dữ liệu đầu trang và chân trang không hợp lệ."

    header = hf_data.get("header") or {}
    if isinstance(header, dict):
        show_app = header.get("show_appendix_box")
        if show_app is not None and not isinstance(show_app, bool):
            return False, "Thuộc tính 'show_appendix_box' phải là kiểu boolean."
        ok, err = _validate_divider_line_config(header.get("divider_line"))
        if not ok:
            return False, err

    footer = hf_data.get("footer") or {}
    if isinstance(footer, dict):
        date_cfg = footer.get("date_line") or {}
        date_text = date_cfg.get("text") if isinstance(date_cfg, dict) else date_cfg
        ok, err = validate_date_line(date_text)
        if not ok:
            return False, err

        sig_tbl = footer.get("signature_table") or {}
        border = (sig_tbl.get("border_style") if isinstance(sig_tbl, dict) else None) or footer.get("signature_border_style")
        if border is not None and str(border).strip().lower() not in VALID_SIGNATURE_BORDER_STYLES:
            return False, "Kiểu viền bảng chữ ký chỉ chấp nhận: none, dashed, solid."

    pn_cfg = hf_data.get("page_number")
    if pn_cfg is None and isinstance(footer, dict):
        pn_cfg = footer.get("page_number")
    return _validate_page_number_config(pn_cfg)
