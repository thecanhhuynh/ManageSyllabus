from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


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


def wtag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def get_or_add_xml(parent, tag_name: str, insert_first: bool = False):
    tag = wtag(tag_name)
    existing = parent.find(tag)
    if existing is not None:
        return existing
    if insert_first:
        el = etree.Element(tag)
        parent.insert(0, el)
        return el
    return etree.SubElement(parent, tag)


def set_cell_bold_text(cell, text: str) -> None:
    cell.text = text
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.font.bold = True


def clear_table_data_rows(table, keep_rows: int = 1) -> None:
    """Xóa các dòng dữ liệu thừa phía sau hàng tiêu đề của bảng DOCX."""
    while len(table.rows) > keep_rows:
        tr = table.rows[-1]._tr
        tr.getparent().remove(tr)


def is_matrix_header_texts(texts: list[str]) -> bool:
    """Kiểm tra danh sách text ô hàng đầu có phải bảng Ma trận CLO-PLO không."""
    if len(texts) <= 1:
        return False
    first = (texts[0] or "").strip().lower()
    return "clos" in first and any("plo" in (t or "").lower() for t in texts[1:])


def is_matrix_table(table) -> bool:
    """Kiểm tra đối tượng python-docx Table có phải bảng Ma trận CLO-PLO không."""
    if not getattr(table, "rows", None) or not table.rows:
        return False
    cells = [c.text.strip().lower() for c in table.rows[0].cells]
    return is_matrix_header_texts(cells)


def is_legend_cell_text(text: str) -> bool:
    """Kiểm tra text ô đầu tiên có phải bảng chú thích mức độ ma trận không."""
    return "không đáp ứng" in (text or "").lower()


def is_legend_table(table) -> bool:
    """Kiểm tra đối tượng python-docx Table có phải bảng chú thích ma trận không."""
    if not getattr(table, "rows", None) or not table.rows or not table.rows[0].cells:
        return False
    return is_legend_cell_text(table.rows[0].cells[0].text)


def merge_column_cells(table, col_idx: int, start_row: int, end_row: int):
    """Gộp dọc các ô trên cùng 1 cột và xóa đoạn trống thừa cuối ô sau khi gộp."""
    if end_row <= start_row:
        return None
    start_cell = table.cell(start_row, col_idx)
    end_cell = table.cell(end_row, col_idx)
    for row_idx in range(start_row + 1, end_row + 1):
        table.cell(row_idx, col_idx).text = ""
    start_cell.merge(end_cell)
    while len(start_cell.paragraphs) > 1 and not start_cell.paragraphs[-1].text.strip():
        p_el = start_cell.paragraphs[-1]._p
        p_el.getparent().remove(p_el)
    return start_cell


LIST_BULLET_PREFIXES: dict[str, str] = {
    "bullet": "• ",
    "dash": "- ",
    "plus": "+ ",
    "square": "▪ ",
    "circle": "◦ ",
    "arrow": "▸ ",
    "none": "",
}


def resolve_bullet_prefix(bullet_style: str | None, index: int = 1) -> str:
    """Sinh ký hiệu đầu dòng (1-based index) cho danh sách text theo cấu hình list_bullet."""
    key = str(bullet_style or "bullet").lower()
    if key == "number":
        return f"{index}. "
    if key == "alpha_lower":
        letter = chr(ord("a") + (max(index, 1) - 1) % 26)
        return f"{letter}. "
    if key == "alpha_upper":
        letter = chr(ord("A") + (max(index, 1) - 1) % 26)
        return f"{letter}. "
    return LIST_BULLET_PREFIXES.get(key, "• ")
