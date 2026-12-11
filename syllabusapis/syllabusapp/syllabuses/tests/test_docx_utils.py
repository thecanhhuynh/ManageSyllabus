"""Unit tests cho module helper dùng chung handlers/docx_utils.py."""

import io
from django.test import SimpleTestCase
from docx import Document
from lxml import etree

from handlers.docx_utils import (
    W_NS,
    get_or_add_xml,
    render_docx_template,
    set_cell_bold_text,
    wtag,
)


class DocxUtilsTestCase(SimpleTestCase):
    """Kiểm thử các hàm tiện ích OOXML, python-docx và docxtpl."""

    def test_wtag_formats_clark_notation(self):
        """Kiểm tra wtag() trả về đúng Clark notation với W_NS."""
        self.assertEqual(wtag("jc"), f"{{{W_NS}}}jc")
        self.assertEqual(wtag("shd"), f"{{{W_NS}}}shd")

    def test_get_or_add_xml_creates_and_reuses_child(self):
        """Kiểm tra get_or_add_xml() tạo mới và tái sử dụng phần tử con."""
        parent = etree.Element(wtag("p"))
        etree.SubElement(parent, wtag("r"))

        p_pr = get_or_add_xml(parent, "pPr", insert_first=True)
        self.assertEqual(parent[0], p_pr)

        same_p_pr = get_or_add_xml(parent, "pPr", insert_first=True)
        self.assertIs(p_pr, same_p_pr)

        jc = get_or_add_xml(p_pr, "jc")
        self.assertEqual(jc.tag, wtag("jc"))

    def test_render_docx_template_replaces_scalar_placeholders(self):
        """Kiểm tra render_docx_template() điền biến [[...]] từ Document."""
        doc = Document()
        doc.add_paragraph("Môn học: [[SUBJECT_NAME]]")

        out_buf = render_docx_template(doc, {"SUBJECT_NAME": "Lập trình Python"})
        self.assertIsInstance(out_buf, io.BytesIO)

        rendered = Document(out_buf)
        self.assertEqual(rendered.paragraphs[0].text, "Môn học: Lập trình Python")

    def test_set_cell_bold_text_sets_text_and_bold(self):
        """Kiểm tra set_cell_bold_text() gán chữ và bật in đậm toàn bộ run."""
        doc = Document()
        table = doc.add_table(rows=1, cols=1)
        cell = table.rows[0].cells[0]

        set_cell_bold_text(cell, "Tiêu đề cột")
        self.assertEqual(cell.text, "Tiêu đề cột")
        self.assertTrue(all(r.font.bold for p in cell.paragraphs for r in p.runs))
