from typing import Optional

V3_REQUIRED_STYLE_KEYS = {
    "SYLLABUS_TITLE",
    "SYLLABUS_HEADING_1",
    "SYLLABUS_HEADING_2",
    "SYLLABUS_BODY",
}

HEADER_LINE_STYLE_KEYS = {
    "SYLLABUS_HEADER_LINE_1",
    "SYLLABUS_HEADER_LINE_2",
    "SYLLABUS_TITLE",
}

STYLE_KEY_LABELS = {
    "SYLLABUS_HEADER_LINE_1": "Tiêu đề đầu trang (dòng 1)",
    "SYLLABUS_HEADER_LINE_2": "Tiêu đề đầu trang (dòng 2)",
    "SYLLABUS_TITLE": "Tiêu đề đề cương",
    "SYLLABUS_HEADING_1": "Tiêu đề mục chính",
    "SYLLABUS_HEADING_2": "Tiêu đề tiểu mục",
    "SYLLABUS_BODY": "Nội dung văn bản",
    "SYLLABUS_TABLE_HEADER": "Tiêu đề cột bảng",
    "SYLLABUS_TABLE_BODY": "Nội dung bảng",
}

VALID_ALIGNMENTS = {"LEFT", "CENTER", "RIGHT", "JUSTIFY"}
VALID_DISPLAY_TYPES = {
    "TABLE",
    "TEXT",
    "INLINE_TEXT",
    "CHECKBOX_HORIZONTAL",
    "CHECKBOX_GRID_2COL",
}
VALID_NUMBERING_MODES = {"auto", "none"}
VALID_LIST_BULLETS = {
    "bullet",
    "dash",
    "plus",
    "square",
    "circle",
    "arrow",
    "number",
    "alpha_lower",
    "alpha_upper",
    "none",
}


def get_default_block_layout() -> dict:
    return {
        "schema_version": "3.0",
        "named_styles": {
            "SYLLABUS_HEADER_LINE_1": {
                "word_style_id": "HeaderLine1",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "CENTER",
            },
            "SYLLABUS_HEADER_LINE_2": {
                "word_style_id": "HeaderLine2",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "CENTER",
            },
            "SYLLABUS_TITLE": {
                "word_style_id": "Title",
                "font_name": "Times New Roman",
                "font_size_pt": 16,
                "bold": True,
                "italic": False,
                "alignment": "CENTER",
            },
            "SYLLABUS_HEADING_1": {
                "word_style_id": "Heading1",
                "font_name": "Times New Roman",
                "font_size_pt": 14,
                "bold": True,
                "italic": False,
                "alignment": "LEFT",
                "space_before_pt": 6,
                "space_after_pt": 6,
                "keep_with_next": True,
            },
            "SYLLABUS_HEADING_2": {
                "word_style_id": "Heading2",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "LEFT",
                "keep_with_next": True,
            },
            "SYLLABUS_BODY": {
                "word_style_id": "Normal",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": False,
                "italic": False,
                "alignment": "JUSTIFY",
            },
            "SYLLABUS_TABLE_HEADER": {
                "word_style_id": "TableParagraph",
                "font_name": "Times New Roman",
                "font_size_pt": 11,
                "bold": True,
                "alignment": "CENTER",
            },
            "SYLLABUS_TABLE_BODY": {
                "word_style_id": "TableParagraph",
                "font_name": "Times New Roman",
                "font_size_pt": 11,
                "bold": False,
                "alignment": "LEFT",
            },
        },
        "table_structures": {
            "SYLLABUS_TABLE_HEADER": {
                "font_name": "Times New Roman",
                "font_size_pt": 12,
                "bold": True,
                "alignment": "CENTER",
                "cell_fill_hex": "D9D9D9",
                "border_color": "000000",
            },
            "SYLLABUS_TABLE_BODY": {
                "font_name": "Times New Roman",
                "font_size_pt": 12,
                "bold": False,
                "alignment": "LEFT",
                "cell_fill_hex": None,
                "border_color": "000000",
            },
        },
    }


def _format_style_label(key: str) -> str:
    return STYLE_KEY_LABELS.get(key, key)


def _check_required_style_keys(named_styles: dict) -> Optional[str]:
    keys = set(named_styles.keys())
    if V3_REQUIRED_STYLE_KEYS.issubset(keys) or HEADER_LINE_STYLE_KEYS.issubset(keys):
        return None
    missing = sorted(V3_REQUIRED_STYLE_KEYS - keys)
    missing_labels = ", ".join(_format_style_label(k) for k in missing)
    return (
        f"Không thể ban hành đề cương mẫu vì thiếu cấu hình định dạng cơ bản: "
        f"{missing_labels}. Vui lòng tải lại trang hoặc kiểm tra lại cấu hình định dạng."
    )


def _validate_named_styles(named_styles: dict) -> Optional[str]:
    if not isinstance(named_styles, dict):
        return "Thiếu cấu hình kiểu chữ mặc định của đề cương mẫu. Vui lòng tải lại trang và thử lại."

    for key, config in named_styles.items():
        label = _format_style_label(key)
        if not isinstance(config, dict):
            return f"Cấu hình định dạng của '{label}' không hợp lệ. Vui lòng tải lại trang và thử lại."
        if not config.get("word_style_id"):
            return f"Cấu hình định dạng của '{label}' bị thiếu mã kiểu định dạng Word. Vui lòng đặt lại định dạng mặc định."
        alignment = config.get("alignment")
        if alignment and alignment.upper() not in VALID_ALIGNMENTS:
            return (
                f"Kiểu căn lề '{alignment}' của '{label}' không hợp lệ "
                f"(chỉ chấp nhận: Trái, Giữa, Phải, Canh đều)."
            )

    return None


def validate_block_layout(block_layout) -> Optional[str]:
    if not isinstance(block_layout, dict):
        return "Dữ liệu cấu hình định dạng đề cương mẫu không hợp lệ. Vui lòng tải lại trang và thử lại."

    named_styles = block_layout.get("named_styles")
    style_err = _validate_named_styles(named_styles)
    if style_err:
        return style_err

    missing_err = _check_required_style_keys(named_styles)
    if missing_err:
        return missing_err

    return _validate_layout_table_flags(block_layout)


def _validate_layout_table_flags(block_layout: dict) -> Optional[str]:
    for key in ("prevent_row_split", "repeat_table_header"):
        val = block_layout.get(key)
        if val is not None and not isinstance(val, bool):
            return f"Cấu hình '{key}' phải là kiểu đúng/sai (boolean)."
    return None


def validate_block_config(config) -> Optional[str]:
    if config is None:
        return None
    if not isinstance(config, dict):
        return "Cấu hình block không hợp lệ."

    disp = config.get("display_type")
    if disp is not None and str(disp).strip().upper() not in VALID_DISPLAY_TYPES:
        return f"Kiểu hiển thị '{disp}' không được hỗ trợ."

    numbering = config.get("numbering_mode")
    if numbering is not None and str(numbering).strip().lower() not in VALID_NUMBERING_MODES:
        return "Chế độ đánh số chỉ chấp nhận 'auto' hoặc 'none'."

    bullet = config.get("list_bullet")
    if bullet is not None and str(bullet).strip().lower() not in VALID_LIST_BULLETS:
        return f"Kiểu ký tự đầu dòng '{bullet}' không được hỗ trợ."

    return _validate_block_config_scalars(config)


def _validate_block_config_scalars(config: dict) -> Optional[str]:
    for key in ("prevent_row_split", "repeat_table_header", "table_header_bold", "group_italic"):
        val = config.get(key)
        if val is not None and not isinstance(val, bool):
            return f"Thuộc tính '{key}' phải là kiểu boolean."

    indent = config.get("indent_left")
    if indent is not None:
        try:
            if float(indent) < 0:
                return "Khoảng thụt lề trái không được nhỏ hơn 0."
        except (TypeError, ValueError):
            return "Khoảng thụt lề trái phải là số hợp lệ."

    list_indent = config.get("list_indent_pt")
    if list_indent is not None:
        try:
            list_indent_val = float(list_indent)
            if list_indent_val < 0 or list_indent_val > 120:
                return "Khoảng thụt lề danh sách phải nằm trong khoảng 0 đến 120 pt."
        except (TypeError, ValueError):
            return "Khoảng thụt lề danh sách phải là số hợp lệ."

    checkbox_gap = config.get("checkbox_gap_pt")
    if checkbox_gap is not None:
        try:
            gap_val = float(checkbox_gap)
            if gap_val < 8 or gap_val > 72:
                return "Khoảng cách sau ô chọn phải nằm trong khoảng 8 đến 72 pt."
        except (TypeError, ValueError):
            return "Khoảng cách sau ô chọn phải là số hợp lệ."
    return None
