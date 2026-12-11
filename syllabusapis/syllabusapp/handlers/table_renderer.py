import re
import html
from lxml import etree

# [Kỹ thuật: Extract Method + Guard Clauses làm phẳng vòng lặp lồng]
# Tách 2 bước con (tìm dòng mẫu [[ROW.xxx]] và nhân bản XML 1 dòng) ra hàm riêng
# giúp render_dynamic_tables gọn, dễ đọc và không lồng 3-4 cấp for/if.
def _find_table_context_key(first_key: str, context_data: dict) -> str | None:
    """Tìm khóa danh sách trong context_data chứa trường first_key."""
    for k, v_list in context_data.items():
        if isinstance(v_list, list) and v_list and first_key in v_list[0]:
            return k
    return None


def _find_loop_row_info(table, context_data: dict) -> tuple[int, list[str], str | None]:
    """Tìm vị trí dòng mẫu chứa [[ROW.xxx]], danh sách khóa và tên bảng dữ liệu."""
    for idx, row in enumerate(table.rows):
        row_text = " ".join(cell.text for cell in row.cells)
        keys = re.findall(r'\[\[\s*ROW\.(\w+)\s*\]\]', row_text)
        if keys:
            return idx, keys, _find_table_context_key(keys[0], context_data)
    return -1, [], None


def _build_cloned_row(loop_row, loop_keys: list[str], item_data: dict):
    """Nhân bản XML của dòng mẫu và thay thế toàn bộ thẻ [[ROW.key]] bằng dữ liệu."""
    row_xml_str = etree.tostring(loop_row._tr, encoding='unicode')
    for key in loop_keys:
        val_escaped = html.escape(str(item_data.get(key, "")))
        row_xml_str = row_xml_str.replace(f"[[ROW.{key}]]", val_escaped)
    return etree.fromstring(row_xml_str.encode('utf-8'))


def render_dynamic_tables(doc, context_data):
    """
    Tìm các bảng có chứa [[ROW.xxx]], clone row dựa trên data từ context_data.
    Lý do dùng lxml string replace: Xử lý triệt để việc thẻ bị Word ngắt thành nhiều thẻ run (<w:r>)
    mà không làm mất định dạng font chữ/căn lề gốc.
    """
    for table in doc.tables:
        loop_row_idx, loop_keys, table_key = _find_loop_row_info(table, context_data)
        if loop_row_idx == -1 or not table_key or table_key not in context_data:
            continue

        loop_row = table.rows[loop_row_idx]
        parent = loop_row._tr.getparent()
        for item_data in context_data[table_key]:
            new_tr = _build_cloned_row(loop_row, loop_keys, item_data)
            parent.insert(parent.index(loop_row._tr), new_tr)
        parent.remove(loop_row._tr)