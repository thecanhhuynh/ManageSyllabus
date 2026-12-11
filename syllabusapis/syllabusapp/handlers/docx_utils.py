"""Các helper dùng chung cho xử lý OOXML, python-docx và docxtpl trong handlers/."""

import io
import jinja2
from docxtpl import DocxTemplate
from lxml import etree

# [Single Source of Truth] Namespace chuẩn của WordprocessingML (OOXML).
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def wtag(name: str) -> str:
    """Chuyển tên thẻ Word (vd: 'jc') sang Clark notation '{W_NS}jc' cho lxml."""
    return f"{{{W_NS}}}{name}"


def get_or_add_xml(parent, tag_name: str, insert_first: bool = False):
    """Tìm thẻ con theo wtag(tag_name); tự tạo mới nếu chưa có.

    Đặt insert_first=True với các thẻ thuộc tính mà chuẩn OOXML bắt buộc
    phải đứng đầu tiên trong phần tử cha (vd: w:pPr, w:rPr, w:tcPr).
    """
    tag = wtag(tag_name)
    existing = parent.find(tag)
    if existing is not None:
        return existing
    if insert_first:
        el = etree.Element(tag)
        parent.insert(0, el)
        return el
    return etree.SubElement(parent, tag)


# [docxtpl] Cầu nối chuẩn giữa python-docx (Document) và docxtpl (DocxTemplate):
# - Tự lưu Document ra BytesIO nếu đầu vào là đối tượng Document.
# - Dùng cú pháp thẻ [[ var ]] (tránh đụng ngoặc nhọn {{ }} của Word/Jinja mặc định).
def render_docx_template(
    doc_or_buf,
    data_context: dict,
    ignore_errors: bool = False,
) -> io.BytesIO:
    """Điền các biến scalar dạng [[...]] bằng DocxTemplate và trả về BytesIO."""
    if isinstance(doc_or_buf, io.BytesIO):
        buf = doc_or_buf
        buf.seek(0)
    else:
        buf = io.BytesIO()
        doc_or_buf.save(buf)
        buf.seek(0)

    tpl = DocxTemplate(buf)
    env = jinja2.Environment(
        variable_start_string="[[",
        variable_end_string="]]",
        autoescape=False,
    )
    if ignore_errors:
        try:
            tpl.render(data_context, jinja_env=env)
        except Exception:
            pass
    else:
        tpl.render(data_context, jinja_env=env)

    out = io.BytesIO()
    tpl.save(out)
    out.seek(0)
    return out


def set_cell_bold_text(cell, text: str) -> None:
    """Gán nội dung văn bản và bật in đậm cho toàn bộ run trong một ô bảng."""
    cell.text = text
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.font.bold = True
