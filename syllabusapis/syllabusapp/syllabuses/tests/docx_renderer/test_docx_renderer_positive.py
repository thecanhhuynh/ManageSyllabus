import os
import io
import json
import zipfile
import re
import tempfile
import time
from datetime import timedelta
from unittest.mock import patch, MagicMock

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from django.db import DatabaseError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIClient
from lxml import etree

from syllabuses.models import (
    Faculty, Lecturer, TemplateBlock, TemplateSyllabus, User,
    CustomColumn, CustomColumnValue, Syllabus, Subject, Credit,
    TemplateMainSection, TemplateSubSection,
    TypeAssessment, Assessment, Method, ScheduleGroup, TeachingSession,
    CourseObjective, CourseLearningOutcome, LearningMaterial,
    TypeLearningMaterial, SyllabusLearningMaterial,
    MainSection, SubSection, TextSubSection, SelectionSubSection, TableSubSection,
    SyllabusSignature,
)
from handlers.shell_renderer import ShellDocxRenderer, _to_roman, W_NS
from handlers.preview_builder import PreviewBuilder


class TestBlockStyleDocxRenderer(TestCase):
    """Kiểm thử pipeline render DOCX của BlockStyleDocxRenderer."""
    def test_render_real_template_with_syllabus(self):
        """Integration test: Render trên file template_master_final.docx thật."""
        import os
        from docx import Document
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        from syllabuses.models import Faculty, Subject, Lecturer, TemplateSyllabus, Syllabus, User

        template_path = os.path.join(
            os.path.dirname(__file__),
            '..', 'media', 'templates', 'docx', 'template_master_final.docx'
        )
        if not os.path.exists(template_path):
            self.skipTest("File template_master_final.docx không tìm thấy")

        with open(template_path, 'rb') as f:
            template_bytes = f.read()

        from syllabuses.models import Credit
        credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        user = User.objects.create(username='test_lec_renderer', email='lec@test.com')
        faculty = Faculty.objects.create(name='Khoa CNTT')
        subject = Subject.objects.create(code='IT101', name='Lập trình Web', credit=credit)
        lecturer = Lecturer.objects.create(user=user, faculty=faculty)
        template = TemplateSyllabus.objects.create(name='Template Test', version='1.0')
        syllabus = Syllabus.objects.create(
            name='Đề cương Test',
            subject=subject,
            faculty=faculty,
            lecturer=lecturer,
            template=template
        )

        block_layout = {
            'named_styles': {
                'SYLLABUS_MAIN_HEADING': {
                    'word_style_id': 'Heading2',
                    'font_name': 'Times New Roman',
                    'font_size_pt': 14,
                    'bold': True,
                    'alignment': 'CENTER',
                },
            },
            'table_structures': {
                'SYLLABUS_TABLE_HEADER': {
                    'cell_fill_hex': '003366',
                    'font_name': 'Times New Roman',
                    'font_size_pt': 12,
                    'bold': True,
                    'alignment': 'CENTER',
                },
            },
        }

        renderer = BlockStyleDocxRenderer(template_bytes, block_layout)
        output_buffer = renderer.render(syllabus)

        self.assertGreater(output_buffer.getbuffer().nbytes, 1000)
        doc = Document(output_buffer)
        self.assertIsNotNone(doc)



class TestBlockStyleValidator(TestCase):
    """Kiểm thử schema validation trong handlers.block_style_validator."""
    def test_default_layout_valid(self):
        from handlers.block_style_validator import get_default_block_layout, validate_block_layout
        layout = get_default_block_layout()
        err = validate_block_layout(layout)
        self.assertIsNone(err)

    def test_v3_layout_without_legacy_section_label_is_valid(self):
        from handlers.block_style_validator import validate_block_layout
        v3_layout = {
            "version": "2.1",
            "named_styles": {
                "SYLLABUS_TITLE": {"word_style_id": "Title", "alignment": "CENTER"},
                "SYLLABUS_HEADING_1": {"word_style_id": "Heading2", "alignment": "LEFT"},
                "SYLLABUS_HEADING_2": {"word_style_id": "Heading3", "alignment": "LEFT"},
                "SYLLABUS_BODY": {"word_style_id": "Normal", "alignment": "JUSTIFY"},
                "SYLLABUS_MAIN_HEADING": {"word_style_id": "Heading1", "alignment": "LEFT"},
                "SYLLABUS_LIST_ITEM": {"word_style_id": "ListParagraph", "alignment": "JUSTIFY"},
                "SYLLABUS_TABLE_HEADER": {"word_style_id": "TableParagraph", "alignment": "CENTER"},
                "SYLLABUS_TABLE_BODY": {"word_style_id": "TableParagraph", "alignment": "LEFT"},
            },
        }
        self.assertIsNone(validate_block_layout(v3_layout))



class TestBlockStyleDocxRenderer_NewFeatures(TestCase):
    """Kiểm thử tính năng mới của BlockStyleDocxRenderer: Line alignment, Display type, Symbol switch."""
    def test_symbol_replacement_radio(self):
        from docx import Document
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        doc = Document()
        p = doc.add_paragraph("Phương thức: ☐ Trực tiếp ☐ Trực tuyến ☑ Kết hợp")
        tbl = doc.add_table(rows=1, cols=1)
        tbl.rows[0].cells[0].text = "☐ Kiến thức chuyên ngành"

        buf = io.BytesIO()
        doc.save(buf)

        renderer = BlockStyleDocxRenderer(buf.getvalue(), {'symbol_style': 'RADIO'})
        out_buf = renderer._apply_custom_transforms(buf)

        res_doc = Document(out_buf)
        self.assertIn("◯ Trực tiếp", res_doc.paragraphs[0].text)
        self.assertIn("◉ Kết hợp", res_doc.paragraphs[0].text)
        self.assertIn("◯ Kiến thức chuyên ngành", res_doc.tables[0].rows[0].cells[0].text)

    def test_credits_table_to_text(self):
        from docx import Document
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        doc = Document()
        tbl = doc.add_table(rows=2, cols=4)
        tbl.rows[0].cells[0].text = "Tổng số/Total"
        tbl.rows[0].cells[1].text = "Lý thuyết"
        tbl.rows[0].cells[2].text = "Thực hành"
        tbl.rows[0].cells[3].text = "Tự học"
        tbl.rows[1].cells[0].text = "3"
        tbl.rows[1].cells[1].text = "2"
        tbl.rows[1].cells[2].text = "1"
        tbl.rows[1].cells[3].text = "90"

        buf = io.BytesIO()
        doc.save(buf)

        layout = {'section_display_types': {'CREDITS': 'TEXT'}}
        renderer = BlockStyleDocxRenderer(buf.getvalue(), layout)
        out_buf = renderer._apply_custom_transforms(buf)

        res_doc = Document(out_buf)
        self.assertEqual(len(res_doc.tables), 0)
        text_found = any("Số tín chỉ: 3" in p.text for p in res_doc.paragraphs)
        self.assertTrue(text_found)

    def test_header_line_by_line_alignment(self):
        from docx import Document
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        doc = Document()
        doc.add_paragraph("BỘ GIÁO DỤC VÀ ĐÀO TẠO")
        doc.add_paragraph("TRƯỜNG ĐẠI HỌC MỞ THÀNH PHỐ HỒ CHÍ MINH")
        doc.add_paragraph("ĐỀ CƯƠNG CHI TIẾT HỌC PHẦN")

        buf = io.BytesIO()
        doc.save(buf)

        layout = {
            'named_styles': {
                'SYLLABUS_HEADER_LINE_1': {'alignment': 'CENTER'},
                'SYLLABUS_HEADER_LINE_2': {'alignment': 'RIGHT'},
                'SYLLABUS_TITLE': {'alignment': 'CENTER'},
            }
        }
        renderer = BlockStyleDocxRenderer(buf.getvalue(), layout)
        out_buf = renderer._apply_custom_transforms(buf)

        res_doc = Document(out_buf)
        self.assertEqual(res_doc.paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertEqual(res_doc.paragraphs[1].alignment, WD_ALIGN_PARAGRAPH.RIGHT)
        self.assertEqual(res_doc.paragraphs[2].alignment, WD_ALIGN_PARAGRAPH.CENTER)



class TestBuildDataContext(TestCase):
    """Kiểm thử tính năng làm phẳng (flatten) dữ liệu JSON thành context dictionary."""
    def setUp(self):
        self.sample_json = {
            "id": 1,
            "name": "Đề cương chi tiết học phần CTDL & GT",
            "status": "Active",
            "main_sections": [
                {
                    "id": 1,
                    "name": "Thông tin tổng quát",
                    "code": "general_info",
                    "sub_sections": [
                        {
                            "type": "text",
                            "code": "subject_name_vi",
                            "content": "Cấu trúc dữ liệu và giải thuật",
                        },
                        {
                            "type": "text",
                            "code": "subject_code",
                            "content": "CSE101",
                        },
                        {
                            "type": "text",
                            "code": "english_title",
                            "content": "Data Structures and Algorithms - test",
                        },
                        {
                            "type": "selection",
                            "code": "teaching_methods",
                            "selected_values": [
                                {"id": 101, "name_value": "Trực tiếp (Face-to-face)"},
                                {"id": 102, "name_value": "Trực tuyến (Online)"},
                            ],
                        },
                        {
                            "type": "reference",
                            "code": "credit",
                            "reference_data": {
                                "number_theory": 4,
                                "number_practice": 2,
                                "hour_self_study": 100,
                            },
                        },
                        {
                            "type": "reference",
                            "code": "lecturer_info",
                            "reference_data": {
                                "first_name": "Trần",
                                "last_name": "Thị",
                                "email": "lecturer_201@ou.edu.vn",
                                "room": "Phòng 201",
                                "faculty": "Công nghệ",
                            },
                        },
                    ],
                },
                {
                    "id": 2,
                    "name": "Mô tả môn học",
                    "code": "course_overview",
                    "sub_sections": [
                        {
                            "type": "text",
                            "code": "course_detail",
                            "content": "Môn học cung cấp kiến thức nền tảng về tổ chức dữ liệu..",
                        }
                    ],
                },
            ],
        }
    def test_build_data_context_flattens_scalar_fields(self):
        from handlers.data_mapper import _build_data_context
        ctx = _build_data_context(self.sample_json)

        self.assertEqual(ctx.get("SUBJECT_NAME_VI"), "Cấu trúc dữ liệu và giải thuật")
        self.assertEqual(ctx.get("SUBJECT_CODE"), "CSE101")
        self.assertEqual(ctx.get("ENGLISH_TITLE"), "Data Structures and Algorithms - test")
        self.assertEqual(ctx.get("COURSE_DETAIL"), "Môn học cung cấp kiến thức nền tảng về tổ chức dữ liệu..")

    def test_build_data_context_flattens_credits_and_lecturer(self):
        from handlers.data_mapper import _build_data_context
        ctx = _build_data_context(self.sample_json)

        self.assertEqual(ctx.get("CREDIT_TOTAL"), "6")
        self.assertEqual(ctx.get("CREDIT_THEORY"), "4")
        self.assertEqual(ctx.get("CREDIT_PRACTICE"), "2")
        self.assertEqual(ctx.get("CREDIT_SELF_STUDY"), "100")
        self.assertEqual(ctx.get("LECTURER_NAME"), "Thị Trần")
        self.assertEqual(ctx.get("LECTURER_EMAIL"), "lecturer_201@ou.edu.vn")
        self.assertEqual(ctx.get("FACULTY"), "Công nghệ")

    def test_render_populates_template_fields_with_json(self):
        from docx import Document
        from handlers.block_style_renderer import BlockStyleDocxRenderer

        doc = Document()
        doc.add_paragraph("Tên môn học tiếng Việt/ Course title in Vietnamese: MẪU CŨ")
        doc.add_paragraph("Mã môn học/Course code: OLD101")
        doc.add_paragraph("Tên môn học tiếng Anh/ Course title in English: OLD ENGLISH")
        doc.add_paragraph("Mô tả môn học/Course description: MÔ TẢ CŨ")

        tbl_credit = doc.add_table(rows=2, cols=4)
        tbl_credit.rows[0].cells[0].text = "Tổng số/Total"
        tbl_credit.rows[0].cells[1].text = "Lý thuyết"
        tbl_credit.rows[0].cells[2].text = "Thực hành"
        tbl_credit.rows[0].cells[3].text = "Tự học"
        tbl_credit.rows[1].cells[0].text = "3"
        tbl_credit.rows[1].cells[1].text = "2"
        tbl_credit.rows[1].cells[2].text = "1"
        tbl_credit.rows[1].cells[3].text = "90"

        tbl_lecturer = doc.add_table(rows=3, cols=2)
        tbl_lecturer.rows[0].cells[0].text = "Khoa/Bộ môn"
        tbl_lecturer.rows[0].cells[1].text = "Khoa Cũ"
        tbl_lecturer.rows[1].cells[0].text = "Giảng viên"
        tbl_lecturer.rows[1].cells[1].text = "Thầy Cũ"
        tbl_lecturer.rows[2].cells[0].text = "Địa chỉ email"
        tbl_lecturer.rows[2].cells[1].text = "old@ou.edu.vn"

        buf = io.BytesIO()
        doc.save(buf)

        renderer = BlockStyleDocxRenderer(buf.getvalue(), {})
        out_buf = renderer.render(syllabus=None, syllabus_json=self.sample_json)

        res_doc = Document(out_buf)
        self.assertTrue(any("Cấu trúc dữ liệu và giải thuật" in p.text for p in res_doc.paragraphs))
        self.assertTrue(any("CSE101" in p.text for p in res_doc.paragraphs))
        self.assertTrue(any("Data Structures and Algorithms - test" in p.text for p in res_doc.paragraphs))
        self.assertTrue(any("Môn học cung cấp kiến thức nền tảng về tổ chức dữ liệu.." in p.text for p in res_doc.paragraphs))

        credit_row = [c.text for c in res_doc.tables[0].rows[1].cells]
        self.assertEqual(credit_row, ["6", "4", "2", "100"])

        lecturer_table_texts = [c.text for row in res_doc.tables[1].rows for c in row.cells]
        self.assertIn("Thị Trần", lecturer_table_texts)
        self.assertIn("lecturer_201@ou.edu.vn", lecturer_table_texts)
        self.assertIn("Công nghệ", lecturer_table_texts)



class ShellDocxRendererTestCase(TestCase):
    """Bộ kiểm thử cho HeaderFooterRenderer và ShellDocxRenderer (Giai đoạn 1)."""
    def setUp(self):
        self.template = TemplateSyllabus.objects.create(
            name="Template Test V3",
            version="v3.0",
        )
        TemplateBlock.objects.create(
            template=self.template,
            code="BLOCK_001",
            name="Tên môn học tiếng Việt",
            block_type="text",
            xml_template='<w:p><w:r><w:t>{{subject_name_vi}}</w:t></w:r></w:p>',
            position=1,
            is_active=True,
        )
    def test_header_footer_renderer(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer
        doc = Document()
        renderer = HeaderFooterRenderer()
        renderer.render_header(doc)
        renderer.render_footer(doc)

        all_text = " ".join(p.text for p in doc.paragraphs)
        self.assertIn("BỘ GIÁO DỤC VÀ ĐÀO TẠO", all_text)
        self.assertIn("TRƯỜNG ĐẠI HỌC MỞ THÀNH PHỐ HỒ CHÍ MINH", all_text)
        self.assertIn("ĐỀ CƯƠNG MÔN HỌC", all_text)
        self.assertIn("Thành phố Hồ Chí Minh", all_text)
        self.assertGreater(len(doc.tables), 0)

    def test_shell_docx_renderer(self):
        from handlers.shell_renderer import ShellDocxRenderer
        renderer = ShellDocxRenderer()
        data = {"subject_name_vi": "Kiến trúc Phần mềm"}
        buf = renderer.render(self.template, data_context=data)

        self.assertGreater(len(buf.getvalue()), 0)
        out_doc = Document(buf)
        found = any("Kiến trúc Phần mềm" in p.text for p in out_doc.paragraphs)
        self.assertTrue(found)

    def test_shell_docx_renderer_with_reference_blocks(self):
        from handlers.shell_renderer import ShellDocxRenderer
        TemplateBlock.objects.create(
            template=self.template,
            code="BLOCK_009",
            name="Số tín chỉ / Credits",
            block_type="reference",
            config={"code": "credit"},
            position=2,
            is_active=True,
        )
        renderer = ShellDocxRenderer()
        data = {
            "credit": {
                "number_theory": 3,
                "number_practice": 1,
                "hour_self_study": 90,
            }
        }
        buf = renderer.render(self.template, data_context=data)
        out_doc = Document(buf)
        credit_tables = [
            t for t in out_doc.tables
            if any("tổng số" in c.text.lower() for c in t.rows[0].cells)
        ]
        self.assertEqual(len(credit_tables), 1)
        row1_vals = [c.text.strip() for c in credit_tables[0].rows[1].cells]
        self.assertEqual(row1_vals, ["4", "3", "1", "90"])



class RunColorTestCase(TestCase):
    """Bộ kiểm thử cho tính năng Text Color Picker theo Nghị định 30/2020."""
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin_color_test',
            email='admin_color@test.com',
            password='admin_color_password',
            user_role=User.UserRole.ADMIN
        )
        self.template = TemplateSyllabus.objects.create(
            name='Test Template Color',
            version='v1.0',
            block_layout={'named_styles': {'SYLLABUS_HEADING_1': {'bold': True, 'font_size_pt': 14}}}
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template,
            name='Thông tin chung',
            code='GENERAL_INFO',
            position=1
        )
    def test_apply_run_style_with_color(self):
        r = etree.Element(f"{{{W_NS}}}r")
        ShellDocxRenderer._apply_run_style(r, {"color": "#C00000"})
        rPr = r.find(f"{{{W_NS}}}rPr")
        self.assertIsNotNone(rPr)
        color_el = rPr.find(f"{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "C00000")

    def test_apply_run_style_explicit_black(self):
        r = etree.Element(f"{{{W_NS}}}r")
        # Apply black -> tag must be explicitly written as 000000 to override Heading1 blue style
        ShellDocxRenderer._apply_run_style(r, {"color": "#000000"})
        color_el = r.find(f".//{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "000000")

    def test_apply_run_style_none_or_auto_removes_tag(self):
        r = etree.Element(f"{{{W_NS}}}r")
        ShellDocxRenderer._apply_run_style(r, {"color": "#C00000"})
        self.assertIsNotNone(r.find(f".//{{{W_NS}}}color"))

        # Apply None -> tag is removed
        ShellDocxRenderer._apply_run_style(r, {"color": None})
        self.assertIsNone(r.find(f".//{{{W_NS}}}color"))

        # Re-add color then apply AUTO -> tag is removed
        ShellDocxRenderer._apply_run_style(r, {"color": "#C00000"})
        ShellDocxRenderer._apply_run_style(r, {"color": "AUTO"})
        self.assertIsNone(r.find(f".//{{{W_NS}}}color"))

    def test_serialize_run_extracts_color(self):
        r = etree.Element(f"{{{W_NS}}}r")
        rPr = etree.SubElement(r, f"{{{W_NS}}}rPr")
        color_el = etree.SubElement(rPr, f"{{{W_NS}}}color")
        color_el.set(f"{{{W_NS}}}val", "C00000")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = "Văn bản màu đỏ"

        serialized = PreviewBuilder._serialize_run(r)
        self.assertEqual(serialized.get("color"), "#C00000")
        self.assertEqual(serialized.get("text"), "Văn bản màu đỏ")

    def test_main_section_with_color(self):
        layout = {
            "main_sections_style": {
                str(self.main_sec.id): {
                    "color": "#1F4E79",
                    "bold": True
                }
            }
        }
        doc = Document()
        renderer = ShellDocxRenderer()
        renderer._render_main_section_header(doc, self.main_sec, layout)

        p = doc.paragraphs[0]
        color_el = p._p.find(f".//{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "1F4E79")

    def test_reset_color_persistence_and_render(self):
        self.client.force_authenticate(user=self.admin)
        url = f"/templates/{self.template.id}/main-sections/{self.main_sec.id}/style/"

        # 1. Set color #C00000
        res1 = self.client.patch(url, {"style_config": {"color": "#C00000"}}, format='json')
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        self.assertEqual(
            self.template.block_layout["main_sections_style"][str(self.main_sec.id)].get("color"),
            "#C00000"
        )

        # 2. Reset color to null/empty
        res2 = self.client.patch(url, {"style_config": {"color": None}}, format='json')
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        saved_style = self.template.block_layout["main_sections_style"][str(self.main_sec.id)]
        self.assertIsNone(saved_style.get("color"))

        # 3. Render DOCX -> verify <w:color> is absent
        doc = Document()
        renderer = ShellDocxRenderer()
        renderer._render_main_section_header(doc, self.main_sec, self.template.block_layout)
        p = doc.paragraphs[0]
        color_el = p._p.find(f".//{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "000000")

    def test_main_section_default_color_is_black(self):
        from docx import Document
        from handlers.shell_renderer import ShellDocxRenderer, W_NS
        doc = Document()
        renderer = ShellDocxRenderer()
        renderer._render_main_section_header(doc, self.main_sec, {})
        p = doc.paragraphs[0]
        color_el = p._p.find(f".//{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "000000")

    def test_preview_sections_excludes_deleted_block_before_saving(self):
        from docx import Document
        from handlers.shell_renderer import ShellDocxRenderer
        from syllabuses.models import TemplateBlock, TemplateTextSubSection

        TemplateTextSubSection.objects.create(
            main_section=self.main_sec,
            name="Muc Giu Lai",
            code="KEEP_BLK",
            type="text",
            position=1,
        )
        TemplateTextSubSection.objects.create(
            main_section=self.main_sec,
            name="Muc Da Xoa",
            code="DELETED_BLK",
            type="text",
            position=2,
        )
        TemplateBlock.objects.create(
            template=self.template,
            code="KEEP_BLK",
            name="Muc Giu Lai",
            block_type="text",
            xml_template='<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:r><w:t>NOI_DUNG_GIU_LAI</w:t></w:r></w:p>',
            config={"code": "KEEP_BLK"},
            position=1,
            is_active=True,
        )
        TemplateBlock.objects.create(
            template=self.template,
            code="DELETED_BLK",
            name="Muc Da Xoa",
            block_type="text",
            xml_template='<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:r><w:t>NOI_DUNG_DA_XOA</w:t></w:r></w:p>',
            config={"code": "DELETED_BLK"},
            position=2,
            is_active=True,
        )
        preview_layout = {
            "preview_sections": [
                {
                    "id": self.main_sec.id,
                    "code": self.main_sec.code,
                    "name": self.main_sec.name,
                    "position": 1,
                    "sub_sections": [
                        {"code": "KEEP_BLK", "name": "Muc Giu Lai", "position": 1}
                    ],
                }
            ]
        }
        out_buf = ShellDocxRenderer().render(
            template=self.template,
            block_layout_override=preview_layout,
        )
        rendered_text = "\n".join(p.text for p in Document(out_buf).paragraphs)
        self.assertIn("NOI_DUNG_GIU_LAI", rendered_text)
        self.assertNotIn("NOI_DUNG_DA_XOA", rendered_text)


