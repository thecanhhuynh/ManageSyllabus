"""
handlers/block_style_validator.py

Kiểm định và cung cấp schema mặc định cho cấu hình Block-based Template Styler (block_layout).
Hỗ trợ kiểm tra Named Styles, Căn lề dòng tiêu đề, Định dạng khối (Table vs Text) và Kiểu ký hiệu (Symbol Style).
Tuân thủ Clean Code: Guard Clauses, Early Return, hàm ngắn <= 30 dòng.
"""

from typing import Optional

V3_REQUIRED_STYLE_KEYS = {
    "SYLLABUS_TITLE",
    "SYLLABUS_HEADING_1",
    "SYLLABUS_HEADING_2",
    "SYLLABUS_BODY",
}

LEGACY_REQUIRED_STYLE_KEYS = {
    "SYLLABUS_MAIN_HEADING",
    "SYLLABUS_SUB_HEADING",
    "SYLLABUS_LIST_ITEM",
    "SYLLABUS_BODY",
    "SYLLABUS_SECTION_LABEL",
    "SYLLABUS_TABLE_HEADER",
    "SYLLABUS_TABLE_BODY",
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
    "SYLLABUS_MAIN_HEADING": "Tiêu đề mục chính",
    "SYLLABUS_HEADING_1": "Tiêu đề mục chính",
    "SYLLABUS_SUB_HEADING": "Tiêu đề tiểu mục",
    "SYLLABUS_HEADING_2": "Tiêu đề tiểu mục",
    "SYLLABUS_BODY": "Nội dung văn bản",
    "SYLLABUS_LIST_ITEM": "Danh sách mục",
    "SYLLABUS_SECTION_LABEL": "Nhãn tiêu đề mục/bảng",
    "SYLLABUS_TABLE_HEADER": "Tiêu đề cột bảng",
    "SYLLABUS_TABLE_BODY": "Nội dung bảng",
}

VALID_ALIGNMENTS = {"LEFT", "CENTER", "RIGHT", "JUSTIFY"}
VALID_DISPLAY_TYPES = {"TABLE", "TEXT"}
VALID_SYMBOL_STYLES = {"CHECKBOX", "RADIO"}

def get_default_block_layout() -> dict:
    """Trả về block_layout mặc định theo schema V2.1 chuẩn."""
    return {
        "schema_version": "2.1",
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
            "SYLLABUS_MAIN_HEADING": {
                "word_style_id": "Heading2",
                "font_name": "Times New Roman",
                "font_size_pt": 14,
                "bold": True,
                "italic": False,
                "alignment": "CENTER",
                "space_before_pt": 6,
                "space_after_pt": 6,
            },
            "SYLLABUS_SUB_HEADING": {
                "word_style_id": "01",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "JUSTIFY",
            },
            "SYLLABUS_LIST_ITEM": {
                "word_style_id": "0text1",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": False,
                "italic": False,
                "alignment": "JUSTIFY",
                "line_spacing": 2.0,
            },
            "SYLLABUS_BODY": {
                "word_style_id": "Normal",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": False,
                "italic": False,
                "alignment": "JUSTIFY",
            },
            "SYLLABUS_SECTION_LABEL": {
                "word_style_id": "0bang",
                "font_name": "Times New Roman",
                "font_size_pt": 13,
                "bold": True,
                "italic": False,
                "alignment": "LEFT",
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
        "section_display_types": {
            "ADMINISTRATION_OF_COURSE": "TABLE",
            "CREDITS": "TABLE",
        },
        "symbol_style": "CHECKBOX",
    }

def _format_style_label(key: str) -> str:
    """Ánh xạ mã style kỹ thuật sang tên tiếng Việt dễ hiểu."""
    return STYLE_KEY_LABELS.get(key, key)


def _check_required_style_keys(named_styles: dict) -> Optional[str]:
    """Kiểm tra bộ style bắt buộc theo chuẩn V3 hoặc các chuẩn tương thích cũ."""
    keys = set(named_styles.keys())
    if (
        V3_REQUIRED_STYLE_KEYS.issubset(keys)
        or LEGACY_REQUIRED_STYLE_KEYS.issubset(keys)
        or HEADER_LINE_STYLE_KEYS.issubset(keys)
    ):
        return None
    missing = sorted(V3_REQUIRED_STYLE_KEYS - keys)
    missing_labels = ", ".join(_format_style_label(k) for k in missing)
    return (
        f"Không thể ban hành đề cương mẫu vì thiếu cấu hình định dạng cơ bản: "
        f"{missing_labels}. Vui lòng tải lại trang hoặc kiểm tra lại cấu hình định dạng."
    )


def _validate_named_styles(named_styles: dict) -> Optional[str]:
    """Kiểm tra từng style config trong named_styles."""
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

def _validate_section_display_types(display_types: dict) -> Optional[str]:
    """Kiểm tra tính hợp lệ của section_display_types (TABLE hoặc TEXT)."""
    if not isinstance(display_types, dict):
        return "Cấu hình kiểu hiển thị các mục (bảng/văn bản) không hợp lệ."

    for sec_key, disp_type in display_types.items():
        if str(disp_type).upper() not in VALID_DISPLAY_TYPES:
            return f"Kiểu hiển thị của mục '{sec_key}' không hợp lệ (chỉ nhận dạng Bảng hoặc Văn bản)."

    return None

def _validate_symbol_style(symbol_style: str) -> Optional[str]:
    """Kiểm tra tính hợp lệ của symbol_style (CHECKBOX hoặc RADIO)."""
    if str(symbol_style).upper() not in VALID_SYMBOL_STYLES:
        return "Kiểu ký hiệu lựa chọn không hợp lệ (chỉ nhận dạng Ô đánh dấu hoặc Nút chọn tròn)."
    return None

def validate_block_layout(block_layout) -> Optional[str]:
    """
    Validate toàn diện block_layout trước khi lưu hoặc publish.
    Sử dụng Guard Clauses, trả về chuỗi thông báo lỗi nếu không hợp lệ, None nếu đạt.
    """
    if not isinstance(block_layout, dict):
        return "Dữ liệu cấu hình định dạng đề cương mẫu không hợp lệ. Vui lòng tải lại trang và thử lại."

    named_styles = block_layout.get("named_styles")
    style_err = _validate_named_styles(named_styles)
    if style_err:
        return style_err

    missing_err = _check_required_style_keys(named_styles)
    if missing_err:
        return missing_err

    disp_types = block_layout.get("section_display_types")
    if disp_types is not None:
        disp_err = _validate_section_display_types(disp_types)
        if disp_err:
            return disp_err

    symbol_style = block_layout.get("symbol_style")
    if symbol_style is not None:
        sym_err = _validate_symbol_style(symbol_style)
        if sym_err:
            return sym_err

    return None
