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
            },
            "SYLLABUS_HEADING_2": {
                "word_style_id": "Heading2",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "LEFT",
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

    return None
