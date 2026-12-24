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


class TemplateBackendAPIsTestCase(TestCase):
    """Bộ kiểm thử cho Giai đoạn 3: Backend APIs (Blocks, Custom Columns, Custom Values, Header/Footer, Preview, Export)."""
    def setUp(self):
        self.client = APIClient()
        self.specialist = User.objects.create_user(
            username="specialist_v3",
            password="Password123@",
            user_role="specialist",
        )
        self.client.force_authenticate(user=self.specialist)
        self.template = TemplateSyllabus.objects.create(
            name="Template Test APIs V3",
            version="v3.0",
        )
        self.faculty = Faculty.objects.create(name="Khoa Công nghệ Thông tin")
        self.lecturer = Lecturer.objects.create(user=self.specialist, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=90)
        self.subject = Subject.objects.create(name="Lập trình Python", code="PYT101", credit=self.credit)
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Python",
            template=self.template,
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
        )
    def test_blocks_api_list_and_create(self):
        url = f"/templates/{self.template.id}/blocks/"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 0)

        create_data = {
            "code": "BLOCK_001",
            "name": "Tên môn học tiếng Việt",
            "block_type": "text",
            "xml_template": "<w:p><w:r><w:t>{{name}}</w:t></w:r></w:p>",
            "position": 1,
        }
        post_resp = self.client.post(url, create_data, format="json")
        self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(post_resp.data["code"], "BLOCK_001")

    def test_blocks_api_bulk_reorder(self):
        b1 = TemplateBlock.objects.create(template=self.template, code="B1", name="B1", block_type="text", position=1)
        b2 = TemplateBlock.objects.create(template=self.template, code="B2", name="B2", block_type="text", position=2)
        url = f"/templates/{self.template.id}/blocks/"
        resp = self.client.post(url, {"blocks": [{"id": b1.id, "position": 2}, {"id": b2.id, "position": 1}]}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        b1.refresh_from_db()
        b2.refresh_from_db()
        self.assertEqual(b1.position, 2)
        self.assertEqual(b2.position, 1)

    def test_custom_columns_api_create_and_limit_10(self):
        url = f"/templates/{self.template.id}/custom-columns/"
        data = {
            "table_code": "credit",
            "column_label": "Số buổi học",
            "column_type": "int",
        }
        resp = self.client.post(url, data, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["column_key"], "custom_credit_001")

        for i in range(2, 11):
            CustomColumn.objects.create(
                template=self.template,
                table_code="credit",
                column_key=f"custom_credit_{i:03d}",
                column_label=f"Cột {i}",
            )

        resp_limit = self.client.post(url, data, format="json")
        self.assertEqual(resp_limit.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("10 cột", resp_limit.data.get("error", ""))

    def test_header_footer_api(self):
        url = f"/templates/{self.template.id}/header-footer/"
        get_resp = self.client.get(url)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)

        patch_data = {
            "header": {"title": "TRƯỜNG ĐẠI HỌC MỞ TP.HCM"},
            "footer": {"date_line": {"text": "TP.HCM, ngày {DD} tháng {MM} năm {YYYY}"}},
        }
        patch_resp = self.client.patch(url, patch_data, format="json")
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        self.assertEqual(self.template.block_layout["header_footer"]["header"]["title"], "TRƯỜNG ĐẠI HỌC MỞ TP.HCM")

    def test_syllabus_custom_values_api(self):
        col = CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_001",
            column_label="Số buổi",
        )
        url = f"/syllabuses/{self.syllabus.id}/custom-values/"
        post_data = {
            "values": [
                {"column_id": col.id, "object_id": "1", "value": "15"}
            ]
        }
        post_resp = self.client.post(url, post_data, format="json")
        self.assertEqual(post_resp.status_code, status.HTTP_200_OK)

        get_resp = self.client.get(url)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(get_resp.data), 1)
        self.assertEqual(get_resp.data[0]["value"], "15")

    def test_lecturer_can_fetch_custom_columns(self):
        lecturer_user = User.objects.create_user(
            username="lecturer_custom_cols",
            password="Password123@",
            user_role="lecturer",
        )
        CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_002",
            column_label="Ghi chú tín chỉ",
        )
        self.client.force_authenticate(user=lecturer_user)
        url = f"/templates/{self.template.id}/custom-columns/"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(len(resp.data) >= 1)

    def test_preview_template_endpoint(self):
        url = f"/templates/{self.template.id}/preview/"
        resp = self.client.post(url, {}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("preview_url", resp.data)

    def test_export_syllabus_with_blocks(self):
        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = self.specialist
        self.syllabus.save()
        TemplateBlock.objects.create(
            template=self.template,
            code="BLOCK_001",
            name="Tên môn học tiếng Việt",
            block_type="text",
            xml_template="<w:p><w:r><w:t>{{subject_name_vi}}</w:t></w:r></w:p>",
            position=1,
        )
        url = f"/export-syllabus/{self.syllabus.id}/"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp["Content-Type"], "application/vnd.openxmlformats-officedocument.wordprocessingml.document")



class TemplateBlockStyleHelpersTestCase(TestCase):
    """Bộ kiểm thử cho các hàm tiện ích style XML và chuyển đổi số La Mã."""
    def test_to_roman_standard_and_extended(self):
        self.assertEqual(_to_roman(1), "I")
        self.assertEqual(_to_roman(4), "IV")
        self.assertEqual(_to_roman(9), "IX")
        self.assertEqual(_to_roman(10), "X")
        self.assertEqual(_to_roman(11), "XI")
        self.assertEqual(_to_roman(14), "XIV")
        self.assertEqual(_to_roman(20), "XX")

    def test_apply_style_font_and_size_and_underline(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        out = ShellDocxRenderer._apply_style_to_xml(
            sample_xml,
            {"font_name": "Times New Roman", "font_size_pt": 14, "underline": True}
        )
        self.assertIn('w:ascii="Times New Roman"', out)
        self.assertIn('w:hAnsi="Times New Roman"', out)
        self.assertIn('w:cs="Times New Roman"', out)
        self.assertIn('<w:sz w:val="28"', out)
        self.assertIn('<w:szCs w:val="28"', out)
        self.assertIn('<w:u w:val="single"', out)

    def test_apply_style_bold_italic_toggle(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        out = ShellDocxRenderer._apply_style_to_xml(
            sample_xml,
            {"bold": True, "italic": False}
        )
        self.assertIn('<w:b', out)
        self.assertNotIn('<w:i', out)

    def test_apply_style_alignment_and_spacing(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        out = ShellDocxRenderer._apply_style_to_xml(
            sample_xml,
            {
                "alignment": "center",
                "line_spacing": 1.5,
                "space_before_pt": 6,
                "space_after_pt": 12,
            }
        )
        self.assertIn('<w:jc w:val="center"', out)
        self.assertIn('w:line="360"', out)
        self.assertIn('w:lineRule="auto"', out)
        self.assertIn('w:before="120"', out)
        self.assertIn('w:after="240"', out)

    def test_apply_style_justify_maps_to_both(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        out = ShellDocxRenderer._apply_style_to_xml(sample_xml, {"alignment": "justify"})
        self.assertIn('<w:jc w:val="both"', out)

    def test_apply_style_cascade_priority(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        fallback = {"font_name": "Calibri", "font_size_pt": 11, "bold": False}
        block_cfg = {"font_size_pt": 13, "bold": True}
        out = ShellDocxRenderer._apply_style_to_xml(sample_xml, block_cfg, fallback)
        self.assertIn('w:ascii="Calibri"', out)
        self.assertIn('<w:sz w:val="26"', out)
        self.assertIn('<w:b', out)

    def test_apply_style_table_xml_support(self):
        tbl_xml = '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell 1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
        out = ShellDocxRenderer._apply_style_to_xml(tbl_xml, {"font_name": "Arial", "font_size_pt": 10})
        self.assertIn('w:ascii="Arial"', out)
        self.assertIn('<w:sz w:val="20"', out)

    def test_render_block_with_custom_style_overrides_syllabus_body(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="TXT_02",
            name="Text 2",
            block_type="text",
            xml_template="<w:p><w:r><w:t>Custom</w:t></w:r></w:p>",
            style_config={"font_size_pt": 16, "bold": True},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_BODY": {"font_name": "Times New Roman", "font_size_pt": 12, "bold": False}
            }
        }
        renderer._render_block(doc, block, {}, block_layout)
        p = doc.paragraphs[-1]
        xml = p._p.xml
        self.assertIn('w:ascii="Times New Roman"', xml)
        self.assertIn('<w:sz w:val="32"', xml)
        self.assertIn('<w:b', xml)

    def test_render_reference_block_title_styling(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="credit",
            name="1. Số tín chỉ",
            block_type="reference",
            style_config={},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Calibri", "font_size_pt": 13, "italic": True}
            }
        }
        sub_sections_map = {"credit": {"type": "reference", "code": "credit", "reference_data": {}}}
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        title_p = doc.paragraphs[0]
        self.assertEqual(title_p.text, "1. Số tín chỉ")
        xml = title_p._p.xml
        self.assertIn('w:ascii="Calibri"', xml)
        self.assertIn('<w:sz w:val="26"', xml)
        self.assertIn('<w:i', xml)
        self.assertIn('<w:b', xml)

    def test_reference_block_credit_paragraphs_styled(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="lecturer_info",
            name="2. Lecturer Information",
            block_type="reference",
            style_config={"font_name": "Calibri", "font_size_pt": 11, "italic": True},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Arial", "font_size_pt": 14, "bold": True},
                "SYLLABUS_BODY": {"font_name": "Times New Roman", "font_size_pt": 10},
            }
        }
        sub_sections_map = {
            "lecturer_info": {
                "type": "reference",
                "code": "lecturer_info",
                "reference_data": {
                    "first_name": "Nam",
                    "last_name": "Nguyen",
                    "email": "nam@example.com",
                    "room": "A101",
                    "faculty": "CNTT",
                },
            }
        }
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        self.assertGreater(len(doc.paragraphs), 1)
        for p in doc.paragraphs[1:]:
            xml = p._p.xml
            self.assertIn('w:ascii="Calibri"', xml)
            self.assertIn('<w:sz w:val="22"', xml)
            self.assertIn('<w:i', xml)

    def test_reference_block_credit_header_styled(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="credit",
            name="1. Số tín chỉ",
            block_type="reference",
            style_config={"font_name": "Calibri", "font_size_pt": 11},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Arial", "font_size_pt": 14, "bold": True},
                "SYLLABUS_TABLE_HEADER": {"font_name": "Arial", "font_size_pt": 10, "bold": True, "alignment": "center"},
                "SYLLABUS_TABLE_BODY": {"font_name": "Times New Roman", "font_size_pt": 10},
            }
        }
        sub_sections_map = {
            "credit": {
                "type": "reference",
                "code": "credit",
                "reference_data": {"number_theory": 2, "number_practice": 1, "hour_self_study": 30},
            }
        }
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        self.assertGreater(len(doc.tables), 0)
        table = doc.tables[0]
        header_p = table.rows[0].cells[0].paragraphs[0]
        xml = header_p._p.xml
        self.assertIn('w:ascii="Calibri"', xml)
        self.assertIn('<w:jc w:val="center"', xml)
        self.assertIn('<w:b', xml)

    def test_reference_block_credit_body_styled(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="credit",
            name="1. Số tín chỉ",
            block_type="reference",
            style_config={"font_name": "Calibri", "font_size_pt": 11},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Arial", "font_size_pt": 14, "bold": True},
                "SYLLABUS_TABLE_HEADER": {"font_name": "Arial", "font_size_pt": 10, "bold": True},
                "SYLLABUS_TABLE_BODY": {"font_name": "Times New Roman", "font_size_pt": 10},
            }
        }
        sub_sections_map = {
            "credit": {
                "type": "reference",
                "code": "credit",
                "reference_data": {"number_theory": 2, "number_practice": 1, "hour_self_study": 30},
            }
        }
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        self.assertGreater(len(doc.tables), 0)
        table = doc.tables[0]
        body_p = table.rows[1].cells[0].paragraphs[0]
        xml = body_p._p.xml
        self.assertIn('w:ascii="Calibri"', xml)
        self.assertIn('<w:sz w:val="22"', xml)

    def test_reference_block_nested_table_not_touched(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        table = doc.add_table(rows=2, cols=2)
        cell = table.rows[1].cells[1]
        nested = cell.add_table(rows=1, cols=1)
        nested_p = nested.rows[0].cells[0].paragraphs[0]
        nested_r = nested_p.add_run("Nested Content")
        nested_r.font.name = "Courier New"
        block = TemplateBlock(code="tbl", name="Outer Table", style_config={"font_name": "Calibri"})
        block_layout = {
            "named_styles": {
                "SYLLABUS_TABLE_HEADER": {"font_name": "Arial"},
                "SYLLABUS_TABLE_BODY": {"font_name": "Times New Roman"},
            }
        }
        renderer._format_tables([table], block, block_layout)
        nested_xml = nested_p._p.xml
        self.assertNotIn('w:ascii="Calibri"', nested_xml)
        self.assertNotIn('w:ascii="Times New Roman"', nested_xml)

    def test_reference_block_column_styles_override_block_and_named_styles(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="credit",
            name="1. Số tín chỉ",
            block_type="reference",
            config={
                "code": "credit",
                "column_styles": {
                    "credit_total": {"align": "CENTER", "bold": True, "font_name": "Arial"},
                },
            },
            style_config={"font_name": "Calibri", "alignment": "left", "bold": False},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Arial", "font_size_pt": 14, "bold": True},
                "SYLLABUS_TABLE_HEADER": {"font_name": "Arial", "font_size_pt": 10, "bold": True},
                "SYLLABUS_TABLE_BODY": {"font_name": "Times New Roman", "font_size_pt": 10},
            }
        }
        sub_sections_map = {
            "credit": {
                "type": "reference",
                "code": "credit",
                "reference_data": {"number_theory": 2, "number_practice": 1, "hour_self_study": 30},
            }
        }
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        table = doc.tables[0]
        # Col 0 (credit_total) should have column_styles applied
        col0_p = table.rows[1].cells[0].paragraphs[0]
        xml0 = col0_p._p.xml
        self.assertIn('w:ascii="Arial"', xml0)
        self.assertIn('<w:jc w:val="center"', xml0)
        self.assertIn('<w:b', xml0)

        # Col 1 (number_theory) should have block.style_config applied
        col1_p = table.rows[1].cells[1].paragraphs[0]
        xml1 = col1_p._p.xml
        self.assertIn('w:ascii="Calibri"', xml1)
        self.assertIn('<w:jc w:val="left"', xml1)
        self.assertNotIn('<w:b', xml1)

    def test_render_styled_block_applies_draft_configs(self):
        from handlers.shell_renderer import ShellDocxRenderer
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="BLOCK_OBJ_TEST",
            name="Mục tiêu môn học, Chuẩn đầu ra và PLOs",
            block_type="reference",
            config={"code": "objective_outcomes"},
        )
        block_layout = {
            "block_configs": {
                "BLOCK_OBJ_TEST": {
                    "cell_alignments": {"1,0": "CENTER", "2,0": "CENTER"},
                }
            }
        }
        data_ctx = {
            "sub_sections_map": {
                "objective_outcomes": {
                    "type": "reference",
                    "code": "objective_outcomes",
                    "reference_data": [
                        {"content": "Content CO1", "programme_learning_outcomes": []},
                        {"content": "Content CO2", "programme_learning_outcomes": []},
                    ],
                }
            }
        }
        renderer._render_styled_block(
            doc, block, data_ctx, block_layout, data_ctx["sub_sections_map"],
            {}, None, {}, 1, draft_configs=block_layout["block_configs"]
        )
        tbl = doc.tables[0]
        co1_cell = tbl.rows[1].cells[0]
        co2_cell = tbl.rows[2].cells[0]
        self.assertIn('<w:jc w:val="center"/>', co1_cell._tc.xml)
        self.assertIn('<w:jc w:val="center"/>', co2_cell._tc.xml)
        self.assertIn('<w:vAlign w:val="center"/>', co1_cell._tc.xml)
        self.assertIn('<w:vAlign w:val="center"/>', co2_cell._tc.xml)

    def test_column_mapping_with_custom_column_at_end(self):
        doc = Document()
        table = doc.add_table(rows=2, cols=5)
        keys = ShellDocxRenderer._resolve_column_keys(table, "credit")
        self.assertEqual(keys, ["credit_total", "number_theory", "number_practice", "hour_self_study", "4"])

    def test_extract_styles_old_schema_flat(self):
        """Schema cũ dạng phẳng được coi là content_style, title_style rỗng."""
        old_cfg = {"font_name": "Arial", "bold": True}
        title_style, content_style = ShellDocxRenderer._extract_styles(old_cfg)
        self.assertEqual(title_style, {})
        self.assertEqual(content_style, {"font_name": "Arial", "bold": True})

    def test_extract_styles_new_schema_titled(self):
        """Schema mới tách biệt rõ ràng title_style và content_style."""
        new_cfg = {"title_style": {"bold": True}, "content_style": {"italic": True}}
        title_style, content_style = ShellDocxRenderer._extract_styles(new_cfg)
        self.assertEqual(title_style, {"bold": True})
        self.assertEqual(content_style, {"italic": True})

    def test_toggle_xml_element_unset_bold(self):
        """Toggle bold=False xóa hoàn toàn tag w:b khỏi rPr thay vì gán val='0'."""
        rPr = etree.Element(f"{{{W_NS}}}rPr")
        ShellDocxRenderer._toggle_xml_element(rPr, "b", True)
        self.assertIsNotNone(rPr.find(f"{{{W_NS}}}b"))
        ShellDocxRenderer._toggle_xml_element(rPr, "b", False)
        self.assertIsNone(rPr.find(f"{{{W_NS}}}b"))

    def test_render_text_block_with_title_and_content_styles(self):
        """Text block áp dụng độc lập title_style cho label và content_style cho value."""
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="course_name",
            name="Tên học phần",
            block_type="text",
            xml_template='<w:p><w:r><w:t>Label: </w:t></w:r><w:r><w:t>{{course_name}}</w:t></w:r></w:p>',
            style_config={
                "title_style": {"bold": True, "font_name": "Arial", "font_size_pt": 16},
                "content_style": {"italic": True, "font_name": "Times New Roman", "font_size_pt": 12},
            },
        )
        data_ctx = {"course_name": "Cấu trúc dữ liệu"}
        renderer._render_block(doc, block, data_ctx, {})

        p = doc.paragraphs[0]
        xml = p._p.xml

        # Run 0 (title): Arial, size 32, bold
        self.assertIn('w:ascii="Arial"', xml)
        self.assertIn('<w:sz w:val="32"', xml)
        self.assertIn("<w:b", xml)

        # Run 1 (content): Times New Roman, size 24, italic
        self.assertIn('w:ascii="Times New Roman"', xml)
        self.assertIn('<w:sz w:val="24"', xml)
        self.assertIn("<w:i", xml)

    def test_render_selection_block_title_content_separate(self):
        """Selection block cũng tách được title_style và content_style."""
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="teaching_methods",
            name="Phương thức giảng dạy",
            block_type="selection",
            xml_template='<w:p><w:r><w:t>Phương thức: </w:t></w:r><w:r><w:t>{{teaching_methods}}</w:t></w:r></w:p>',
            style_config={
                "title_style": {"bold": True},
                "content_style": {"italic": True},
            },
        )
        renderer._render_block(doc, block, {"teaching_methods": "Trực tiếp"}, {})
        p = doc.paragraphs[0]
        xml = p._p.xml
        self.assertIn("<w:b", xml)
        self.assertIn("<w:i", xml)

    def test_apply_style_to_xml_only_title_run(self):
        """XML chỉ có 1 run không placeholder → coi là title run."""
        renderer = ShellDocxRenderer()
        xml_input = '<w:p><w:r><w:t>Static Label Only</w:t></w:r></w:p>'
        output = renderer._apply_style_to_xml(
            xml_snippet=xml_input,
            title_style={"bold": True},
            content_style={},
            fallback_style={},
        )
        self.assertIn("<w:b", output)

    def test_render_reference_block_title_content_separate(self):
        """Reference block áp dụng độc lập title_style cho Tiêu đề và content_style cho Nội dung."""
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="lecturer_info",
            name="2. Lecturer Information",
            block_type="reference",
            style_config={
                "title_style": {"bold": True, "font_size_pt": 16, "italic": False},
                "content_style": {"italic": True, "font_size_pt": 12, "bold": False},
            },
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_HEADING_2": {"font_name": "Arial", "font_size_pt": 14},
                "SYLLABUS_BODY": {"font_name": "Times New Roman", "font_size_pt": 10},
            }
        }
        sub_sections_map = {
            "lecturer_info": {
                "type": "reference",
                "code": "lecturer_info",
                "reference_data": {
                    "first_name": "Nam",
                    "last_name": "Nguyen",
                    "email": "nam@example.com",
                    "room": "A101",
                    "faculty": "CNTT",
                },
            }
        }
        renderer._render_block(doc, block, {}, block_layout, sub_sections_map)
        self.assertGreater(len(doc.paragraphs), 1)
        title_p = doc.paragraphs[0]
        title_xml = title_p._p.xml
        self.assertIn("<w:b", title_xml)
        self.assertIn('<w:sz w:val="32"', title_xml)
        self.assertNotIn("<w:i", title_xml)

        for content_p in doc.paragraphs[1:]:
            content_xml = content_p._p.xml
            self.assertIn("<w:i", content_xml)
            self.assertIn('<w:sz w:val="24"', content_xml)
            self.assertNotIn("<w:b", content_xml)

    def test_format_paragraphs_accepts_content_style(self):
        """Hàm _format_paragraphs nhận trực tiếp content_style parameter."""
        doc = Document()
        p = doc.add_paragraph("Test content paragraph")
        ShellDocxRenderer._format_paragraphs([p], {"italic": True, "font_size_pt": 11}, {})
        xml = p._p.xml
        self.assertIn("<w:i", xml)
        self.assertIn('<w:sz w:val="22"', xml)



class TemplateBlockPreviewInlineTestCase(TestCase):
    """Bộ kiểm thử cho chức năng Preview Inline block (PreviewBuilder & API endpoint)."""
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_superuser(
            username='test_preview_admin',
            email='admin@test.com',
            password='test123_admin_password'
        )
        self.regular_user = User.objects.create_user(
            username='test_regular_user',
            email='user@test.com',
            password='test123_user_password',
            user_role='user'
        )
        self.template = TemplateSyllabus.objects.create(
            name='Test Template Preview',
            version='v1.0',
            block_layout={
                'named_styles': {
                    'SYLLABUS_HEADING_2': {'bold': True, 'font_size_pt': 14},
                    'SYLLABUS_BODY': {'font_size_pt': 12, 'alignment': 'JUSTIFY'},
                    'SYLLABUS_TABLE_HEADER': {'bold': True, 'alignment': 'CENTER'},
                    'SYLLABUS_TABLE_BODY': {'bold': False, 'alignment': 'LEFT'},
                }
            }
        )
        self.text_block = TemplateBlock.objects.create(
            template=self.template,
            code='test_text',
            name='Tên môn học tiếng Anh',
            block_type='text',
            xml_template='<w:p><w:r><w:t>Label: </w:t></w:r><w:r><w:t>{{english_title}}</w:t></w:r></w:p>',
            style_config={},
            position=1,
        )
        self.reference_block = TemplateBlock.objects.create(
            template=self.template,
            code='credit',
            name='1. Số tín chỉ',
            block_type='reference',
            xml_template='<w:p><w:r><w:t>Tiêu đề</w:t></w:r></w:p>',
            style_config={},
            position=2,
        )
        self.table_block = TemplateBlock.objects.create(
            template=self.template,
            code='test_table',
            name='Bảng mẫu',
            block_type='table',
            xml_template=(
                '<w:tbl>'
                '<w:tr><w:tc><w:tcPr><w:shd w:fill="D9D9D9"/></w:tcPr><w:p><w:r><w:t>Header Cell</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:tcPr><w:shd w:fill="auto"/></w:tcPr><w:p><w:r><w:t>Body Cell</w:t></w:r></w:p></w:tc></w:tr>'
                '</w:tbl>'
            ),
            style_config={},
            position=3,
        )
        self.credit_block = TemplateBlock.objects.create(
            template=self.template,
            code='credit_block',
            name='Số tín chỉ',
            block_type='reference',
            xml_template='<w:p><w:r><w:t>Số tín chỉ</w:t></w:r></w:p>',
            config={'code': 'credit', 'table_code': 'credit', 'display_type': 'TABLE'},
            style_config={},
            position=4,
        )
    def test_build_preview_json_text_block(self):
        """Text block: JSON tách 2 runs với style khác nhau."""
        from handlers.preview_builder import PreviewBuilder

        result = PreviewBuilder.build(
            self.text_block,
            style_config={
                'title_style': {'bold': True, 'font_name': 'Arial'},
                'content_style': {'italic': True, 'font_name': 'Times New Roman'},
            },
        )
        self.assertEqual(result['block_type'], 'text')
        self.assertEqual(len(result['elements']), 1)
        para = result['elements'][0]
        self.assertEqual(para['type'], 'paragraph')
        self.assertEqual(len(para['runs']), 2)
        self.assertTrue(para['runs'][0]['bold'])
        self.assertFalse(para['runs'][0]['italic'])
        self.assertEqual(para['runs'][0]['font_name'], 'Arial')
        self.assertFalse(para['runs'][1]['bold'])
        self.assertTrue(para['runs'][1]['italic'])
        self.assertEqual(para['runs'][1]['font_name'], 'Times New Roman')

    def test_build_preview_json_reference_block(self):
        """Reference block: JSON có paragraph tiêu đề và table nội dung."""
        from handlers.preview_builder import PreviewBuilder

        result = PreviewBuilder.build(self.reference_block, style_config={})
        self.assertEqual(result['block_type'], 'reference')
        self.assertGreaterEqual(len(result['elements']), 2)
        self.assertEqual(result['elements'][0]['type'], 'paragraph')
        self.assertEqual(result['elements'][1]['type'], 'table')
        table = result['elements'][1]
        self.assertGreaterEqual(len(table['rows']), 2)
        self.assertTrue(table['rows'][0]['is_header'])
        self.assertFalse(table['rows'][1]['is_header'])
        body_cell = table['rows'][1]['cells'][0]
        self.assertFalse(body_cell['bold'])
        self.assertFalse(body_cell['italic'])

    def test_build_preview_json_table_block(self):
        """Table block: Verify table có rows + cells với bg_color đúng (header row #D9D9D9)."""
        from handlers.preview_builder import PreviewBuilder

        result = PreviewBuilder.build(self.table_block, style_config={})
        self.assertEqual(result['block_type'], 'table')
        self.assertEqual(len(result['elements']), 1)
        table = result['elements'][0]
        self.assertEqual(table['type'], 'table')
        self.assertEqual(len(table['rows']), 2)
        self.assertEqual(table['rows'][0]['cells'][0]['bg_color'], '#D9D9D9')
        self.assertIsNone(table['rows'][1]['cells'][0]['bg_color'])

    def test_preview_inline_api_endpoint(self):
        """Gọi API endpoint POST preview-inline với auth admin thành công HTTP 200."""
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.text_block.id}/preview-inline/"
        payload = {
            "style_config": {
                "title_style": {"bold": True},
                "content_style": {"italic": True},
            }
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["block_code"], "test_text")
        self.assertEqual(res.data["block_type"], "text")
        self.assertIn("elements", res.data)
        self.assertEqual(len(res.data["elements"]), 1)

    def test_preview_inline_api_auth_required(self):
        """Gọi API không auth -> 401. Gọi với user thường -> 403."""
        url = f"/templates/{self.template.id}/blocks/{self.text_block.id}/preview-inline/"
        res_unauth = self.client.post(url, {}, format="json")
        self.assertEqual(res_unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.regular_user)
        res_user = self.client.post(url, {}, format="json")
        self.assertEqual(res_user.status_code, status.HTTP_403_FORBIDDEN)

    def test_preview_inline_with_draft_custom_columns(self):
        """Body gửi custom_columns -> verify response có table 5 cột, cột 5 = 'Số buổi' / '15'."""
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/preview-inline/"
        payload = {
            "custom_columns": [
                {
                    "column_key": "custom_credit_001",
                    "column_label": "Số buổi",
                    "column_type": "int",
                    "default_value": "15",
                }
            ]
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        tables = [el for el in res.data.get("elements", []) if el.get("type") == "table"]
        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual(len(table["rows"][0]["cells"]), 5)
        self.assertEqual(table["rows"][0]["cells"][4]["text"], "Số buổi")
        self.assertEqual(len(table["rows"][1]["cells"]), 5)
        self.assertEqual(table["rows"][1]["cells"][4]["text"], "15")

    def test_preview_inline_fallback_db_custom_columns(self):
        """Tạo CustomColumn trong DB -> body không gửi custom_columns -> verify fallback DB bảng có 5 cột."""
        CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_001",
            column_label="Số buổi",
            default_value="20",
            is_active=True,
        )
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/preview-inline/"
        res = self.client.post(url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        tables = [el for el in res.data.get("elements", []) if el.get("type") == "table"]
        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual(len(table["rows"][0]["cells"]), 5)
        self.assertEqual(table["rows"][0]["cells"][4]["text"], "Số buổi")
        self.assertEqual(table["rows"][1]["cells"][4]["text"], "20")

    def test_batch_save_success(self):
        """Batch save style_config + config + new_custom_columns thành công."""
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {"title_style": {"bold": True}},
            "config": {"code": "credit", "table_code": "credit", "display_type": "TABLE"},
            "new_custom_columns": [
                {
                    "column_label": "Học vị",
                    "column_type": "text",
                    "default_value": "Tiến sĩ",
                }
            ],
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("block", res.data)
        self.assertIn("created_custom_columns", res.data)
        self.assertEqual(len(res.data["created_custom_columns"]), 1)
        created_col = res.data["created_custom_columns"][0]
        self.assertEqual(created_col["column_label"], "Học vị")
        self.assertEqual(created_col["default_value"], "Tiến sĩ")

        # Verify DB persist
        col_db = CustomColumn.objects.filter(
            template=self.template, table_code="credit", column_label="Học vị", is_active=True
        ).first()
        self.assertIsNotNone(col_db)
        self.assertEqual(col_db.default_value, "Tiến sĩ")

    def test_batch_save_with_level_nested(self):
        """Batch save custom column với level='clos' lưu đúng vào DB."""
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {},
            "config": {"code": "course_learning_outcomes", "table_code": "course_learning_outcomes"},
            "new_custom_columns": [
                {
                    "column_label": "Độ khó",
                    "column_type": "text",
                    "level": "clos",
                }
            ],
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        created_col = res.data["created_custom_columns"][0]
        self.assertEqual(created_col["level"], "clos")
        col_db = CustomColumn.objects.get(id=created_col["id"])
        self.assertEqual(col_db.level, "clos")

    def test_batch_save_with_updated_custom_columns(self):
        """Batch save cập nhật cột đã lưu: đổi label, level, default_value mà không đổi column_key."""
        self.client.force_authenticate(user=self.admin_user)
        col = CustomColumn.objects.create(
            template=self.template,
            table_code="course_learning_outcomes",
            column_key="custom_clo_edit_001",
            column_label="Ghi chú CO",
            column_type="text",
            level="root",
            position=1,
            is_active=True,
        )
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {},
            "config": {"code": "course_learning_outcomes", "table_code": "course_learning_outcomes"},
            "updated_custom_columns": [
                {
                    "id": col.id,
                    "column_label": "Ghi chú CLO",
                    "column_type": "text",
                    "default_value": "Updated",
                    "level": "clos",
                }
            ],
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data.get("updated_custom_columns", [])), 1)
        up_col = res.data["updated_custom_columns"][0]
        self.assertEqual(up_col["column_label"], "Ghi chú CLO")
        self.assertEqual(up_col["level"], "clos")
        self.assertEqual(up_col["column_key"], "custom_clo_edit_001")

        col.refresh_from_db()
        self.assertEqual(col.column_label, "Ghi chú CLO")
        self.assertEqual(col.level, "clos")
        self.assertEqual(col.default_value, "Updated")
        self.assertEqual(col.column_key, "custom_clo_edit_001")

    def test_batch_save_clears_stale_draft_block_styles_and_configs(self):
        """Batch save style_config mới phải xóa block_styles/block_configs cũ để renderer dùng style mới."""
        self.template.block_layout = {
            "block_styles": {self.credit_block.code: {"title_style": {"font_size_pt": 9}}},
            "block_configs": {self.credit_block.code: {"display_type": "INLINE"}},
        }
        self.template.save(update_fields=["block_layout"])

        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {"title_style": {"font_size_pt": 15, "bold": False}},
            "config": {"code": "credit", "table_code": "credit", "display_type": "TABLE"},
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.template.refresh_from_db()
        layout = self.template.block_layout or {}
        self.assertNotIn(self.credit_block.code, layout.get("block_styles", {}))
        self.assertNotIn(self.credit_block.code, layout.get("block_configs", {}))
        self.credit_block.refresh_from_db()
        self.assertEqual(self.credit_block.style_config["title_style"]["font_size_pt"], 15)



class MainSectionStyleTestCase(TestCase):
    """Kiểm thử cấu hình style cho Main Section (Endpoint & Renderer)."""
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username='admin_ms_test',
            email='admin_ms@test.com',
            password='admin_ms_password'
        )
        self.template = TemplateSyllabus.objects.create(
            name='Test Template MainSection',
            version='v1.0',
            block_layout={'named_styles': {'SYLLABUS_HEADING_1': {'bold': True, 'font_size_pt': 14}}}
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template,
            name='Thông tin chung',
            code='GENERAL_INFO',
            position=1
        )
    def test_update_main_section_style_success(self):
        self.client.force_authenticate(user=self.admin)
        url = f"/templates/{self.template.id}/main-sections/{self.main_sec.id}/style/"
        payload = {
            "style_config": {
                "font_size_pt": 20,
                "italic": True,
                "bold": True,
                "space_before_pt": 15,
                "space_after_pt": 10
            }
        }
        res = self.client.patch(url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data.get("status"), "ok")
        self.assertEqual(res.data.get("style_config", {}).get("font_size_pt"), 20)

        self.template.refresh_from_db()
        saved = self.template.block_layout.get("main_sections_style", {}).get(str(self.main_sec.id))
        self.assertIsNotNone(saved)
        self.assertEqual(saved.get("font_size_pt"), 20)
        self.assertTrue(saved.get("italic"))

    def test_render_main_section_header_with_custom_style(self):
        from handlers.shell_renderer import ShellDocxRenderer, W_NS
        from docx import Document

        renderer = ShellDocxRenderer()
        doc = Document()
        block_layout = {
            "named_styles": {"SYLLABUS_HEADING_1": {"bold": True, "font_size_pt": 14}},
            "main_sections_style": {
                str(self.main_sec.id): {
                    "font_size_pt": 20,
                    "italic": True,
                    "space_before_pt": 18,
                    "space_after_pt": 12
                }
            }
        }
        renderer._render_main_section_header(doc, self.main_sec, block_layout)

        p = doc.paragraphs[0]
        self.assertIn("Thông tin chung", p.text)
        pPr = p._p.find(f"{{{W_NS}}}pPr")
        self.assertIsNotNone(pPr)
        spacing = pPr.find(f"{{{W_NS}}}spacing")
        self.assertIsNotNone(spacing)
        self.assertEqual(spacing.get(f"{{{W_NS}}}before"), "360")  # 18 * 20
        self.assertEqual(spacing.get(f"{{{W_NS}}}after"), "240")   # 12 * 20

        # Check run size and italic
        r = p._p.find(f".//{{{W_NS}}}r")
        self.assertIsNotNone(r)
        rPr = r.find(f"{{{W_NS}}}rPr")
        self.assertIsNotNone(rPr)
        sz = rPr.find(f"{{{W_NS}}}sz")
        self.assertIsNotNone(sz)
        self.assertEqual(sz.get(f"{{{W_NS}}}val"), "40")  # 20 * 2
        i_tag = rPr.find(f"{{{W_NS}}}i")
        self.assertIsNotNone(i_tag)



class TemplateLogoUploadTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.specialist = User.objects.create_user(
            username="specialist_logo",
            password="Password123@",
            user_role="specialist",
        )
        self.client.force_authenticate(user=self.specialist)
        self.template = TemplateSyllabus.objects.create(
            name="Template Logo Test",
            version="1.0",
            block_layout={"header_footer": {"header": {}}},
        )
        self.url = f"/templates/{self.template.id}/upload-logo/"
        self.delete_url = f"/templates/{self.template.id}/delete-logo/"
    def test_upload_logo_success(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
            b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        file = SimpleUploadedFile("test_logo.png", png_bytes, content_type="image/png")
        res = self.client.post(self.url, {"logo": file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("logo_url", res.data)
        self.assertTrue(res.data["logo_url"].startswith("/media/templates/logos/"))

        self.template.refresh_from_db()
        saved_url = self.template.block_layout["header_footer"]["header"]["logo_url"]
        self.assertEqual(saved_url, res.data["logo_url"])

    def test_upload_logo_too_large(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        large_bytes = b"0" * (5 * 1024 * 1024 + 1024)
        file = SimpleUploadedFile("big.png", large_bytes, content_type="image/png")
        res = self.client.post(self.url, {"logo": file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("File quá lớn", res.data.get("error", ""))

    def test_delete_logo(self):
        from django.core.files.base import ContentFile
        from django.core.files.storage import default_storage

        rel_path = f"templates/logos/test_del_{self.template.id}.png"
        default_storage.save(rel_path, ContentFile(b"testdata"))
        logo_url = f"/media/{rel_path}"

        self.template.block_layout = {
            "header_footer": {"header": {"logo_url": logo_url}}
        }
        self.template.save(update_fields=["block_layout"])

        res = self.client.delete(self.delete_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data.get("status"), "ok")

        self.assertFalse(default_storage.exists(rel_path))
        self.template.refresh_from_db()
        self.assertIsNone(
            self.template.block_layout["header_footer"]["header"]["logo_url"]
        )

    def test_upload_logo_overwrites_old_logo(self):
        from django.core.files.base import ContentFile
        from django.core.files.storage import default_storage
        from django.core.files.uploadedfile import SimpleUploadedFile

        old_rel = f"templates/logos/old_logo_{self.template.id}.png"
        default_storage.save(old_rel, ContentFile(b"old"))
        self.template.block_layout = {
            "header_footer": {"header": {"logo_url": f"/media/{old_rel}"}}
        }
        self.template.save(update_fields=["block_layout"])

        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
            b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        file = SimpleUploadedFile("new_logo.png", png_bytes, content_type="image/png")
        res = self.client.post(self.url, {"logo": file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(default_storage.exists(old_rel))

    def test_upload_docx_overwrites_old_files(self):
        from django.core.files.storage import default_storage
        from django.core.files.uploadedfile import SimpleUploadedFile
        from docx import Document

        buf = io.BytesIO()
        doc = Document()
        doc.add_paragraph("Template sample")
        doc.save(buf)
        docx_bytes = buf.getvalue()

        upload_url = f"/templates/{self.template.id}/upload-docx/"
        res1 = self.client.post(
            upload_url,
            {"file": SimpleUploadedFile("sample.docx", docx_bytes, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            format="multipart",
        )
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        old_raw = self.template.file.name
        old_clean = self.template.file_clean.name

        res2 = self.client.post(
            upload_url,
            {"file": SimpleUploadedFile("sample_v2.docx", docx_bytes, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            format="multipart",
        )
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        self.assertNotEqual(self.template.file.name, old_raw)
        self.assertFalse(default_storage.exists(old_raw))
        self.assertFalse(default_storage.exists(old_clean))

    def test_clone_template_preserves_all_section_types_and_custom_items(self):
        from syllabuses.models import (
            AttributeGroup,
            CustomColumn,
            TemplateBlock,
            TemplateMainSection,
            TemplateSelectionSubSection,
            TemplateTableSubSection,
            TemplateTextSubSection,
        )

        attr_group = AttributeGroup.objects.create(name="Ngôn ngữ giảng dạy")
        ms = TemplateMainSection.objects.create(
            template=self.template, name="Phần chung", code="general", position=1
        )
        TemplateTextSubSection.objects.create(
            main_section=ms, name="Tên môn học", code="subject_name_vi", type="text", position=1, place_holder="Nhập tên"
        )
        TemplateTextSubSection.objects.create(
            main_section=ms, name="Ghi chú tự thêm", code="CUSTOM_TEXT_999", type="text", position=2, place_holder="Tùy biến"
        )
        TemplateSelectionSubSection.objects.create(
            main_section=ms, name="Ngôn ngữ", code="language", type="selection", position=3, attribute_group_id=attr_group.id
        )
        TemplateTableSubSection.objects.create(
            main_section=ms,
            name="Bảng tự custom",
            code="CUSTOM_TABLE_999",
            type="table",
            position=4,
            table_schema={"columns": [{"field": "c_1", "headerName": "Cột 1"}], "rows": []},
        )
        TemplateSubSection.objects.create(
            main_section=ms, name="Tín chỉ", code="credit", type="reference", position=5
        )
        CustomColumn.objects.create(
            template=self.template, table_code="teaching_schedule", column_label="Ghi chú GV", default_value="-"
        )
        from services.template.template_block_sync_service import TemplateBlockSyncService
        TemplateBlockSyncService.sync_blocks_for_template(self.template)

        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            {"new_name": "Template Cloned Full", "new_version": "v2.0"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        cloned_id = res.data["id"]

        cloned_subs = TemplateSubSection.objects.filter(main_section__template_id=cloned_id)
        self.assertEqual(
            set(cloned_subs.values_list("code", "type")),
            {
                ("subject_name_vi", "text"),
                ("CUSTOM_TEXT_999", "text"),
                ("language", "selection"),
                ("CUSTOM_TABLE_999", "table"),
                ("credit", "reference"),
            },
        )
        self.assertEqual(TemplateBlock.objects.filter(template_id=cloned_id, is_active=True).count(), 5)
        self.assertEqual(CustomColumn.objects.filter(template_id=cloned_id, is_active=True).count(), 1)



class BulkSpacingTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.specialist = User.objects.create_user(
            username="specialist_bulk",
            password="Password123@",
            user_role="specialist",
        )
        self.client.force_authenticate(user=self.specialist)
        self.template = TemplateSyllabus.objects.create(
            name="Template Bulk Spacing Test",
            version="1.0",
            block_layout={},
        )
        self.url = f"/templates/{self.template.id}/bulk-spacing/"
        self.rollback_url = f"/templates/{self.template.id}/rollback-bulk-spacing/"

        self.ms1 = TemplateMainSection.objects.create(
            template=self.template,
            code="MS_001",
            position=1,
        )
        self.ms2 = TemplateMainSection.objects.create(
            template=self.template,
            code="MS_002",
            position=2,
        )
        self.sub1 = TemplateSubSection.objects.create(
            main_section=self.ms1,
            code="SUB_001",
            type="text",
            position=1,
        )
        self.sub2 = TemplateSubSection.objects.create(
            main_section=self.ms2,
            code="SUB_002",
            type="table",
            position=2,
        )

        self.block1 = TemplateBlock.objects.create(
            template=self.template,
            code="SUB_001",
            name="Block 1",
            block_type="text",
            xml_template="<w:p/>",
            style_config={"content_style": {"font_name": "Arial", "line_spacing": 1.0}},
            position=1,
        )
        self.block2 = TemplateBlock.objects.create(
            template=self.template,
            code="SUB_002",
            name="Block 2",
            block_type="table",
            xml_template="<w:tbl/>",
            style_config={"content_style": {"font_name": "Calibri"}},
            position=2,
        )
    def test_apply_all_with_overwrite(self):
        payload = {
            "scope": "all",
            "spacing": {"line_spacing": 1.5, "space_before_pt": 3, "space_after_pt": 6},
            "overwrite": True,
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data.get("dry_run"))
        self.assertEqual(res.data.get("updated_count"), 2)
        self.assertTrue(res.data.get("can_rollback"))

        self.block1.refresh_from_db()
        self.block2.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["line_spacing"], 1.5)
        self.assertEqual(self.block1.style_config["content_style"]["space_before_pt"], 3)
        self.assertEqual(self.block2.style_config["content_style"]["line_spacing"], 1.5)

    def test_apply_without_overwrite(self):
        self.block1.style_config = {"content_style": {"line_spacing": 2.0}}
        self.block1.save(update_fields=["style_config"])

        payload = {
            "scope": "all",
            "spacing": {"line_spacing": 1.15, "space_after_pt": 8},
            "overwrite": False,
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.block1.refresh_from_db()
        self.block2.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["line_spacing"], 2.0)
        self.assertEqual(self.block1.style_config["content_style"]["space_after_pt"], 8)
        self.assertEqual(self.block2.style_config["content_style"]["line_spacing"], 1.15)

    def test_scope_main_section(self):
        payload = {
            "scope": "main_section",
            "scope_value": self.ms1.id,
            "spacing": {"line_spacing": 1.5},
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data.get("updated_count"), 1)

        self.block1.refresh_from_db()
        self.block2.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["line_spacing"], 1.5)
        self.assertNotIn("line_spacing", self.block2.style_config.get("content_style", {}))

    def test_scope_block_type(self):
        payload = {
            "scope": "block_type",
            "scope_value": "text",
            "spacing": {"space_after_pt": 12},
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data.get("updated_count"), 1)

        self.block1.refresh_from_db()
        self.block2.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["space_after_pt"], 12)
        self.assertNotIn("space_after_pt", self.block2.style_config.get("content_style", {}))

    def test_bulk_full_style_selected_blocks_and_rollback(self):
        payload = {
            "scope": "selected",
            "scope_value": [self.block2.id],
            "title_style": {"font_name": "Arial", "font_size_pt": 14, "bold": True},
            "content_style": {"font_name": "Times New Roman", "alignment": "JUSTIFY", "color": "#1F2937"},
            "overwrite": True,
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data.get("updated_count"), 1)

        self.block1.refresh_from_db()
        self.block2.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["font_name"], "Arial")
        self.assertEqual(self.block2.style_config["title_style"]["font_name"], "Arial")
        self.assertEqual(self.block2.style_config["title_style"]["font_size_pt"], 14)
        self.assertEqual(self.block2.style_config["content_style"]["font_name"], "Times New Roman")
        self.assertEqual(self.block2.style_config["content_style"]["alignment"], "JUSTIFY")

        rollback_res = self.client.post(self.rollback_url)
        self.assertEqual(rollback_res.status_code, status.HTTP_200_OK)
        self.block2.refresh_from_db()
        self.assertEqual(self.block2.style_config["content_style"]["font_name"], "Calibri")
        self.assertNotIn("title_style", self.block2.style_config)

    def test_bulk_reset_to_default_and_rollback(self):
        self.block1.style_config = {
            "title_style": {"bold": True, "font_size_pt": 15},
            "content_style": {"font_name": "Arial", "line_spacing": 2.0},
        }
        self.block1.save(update_fields=["style_config"])

        res = self.client.post(
            self.url,
            {"scope": "all", "reset_default": True, "reset_title": True, "reset_content": True},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data.get("can_rollback"))
        self.block1.refresh_from_db()
        self.assertEqual(self.block1.style_config, {})

        rollback_res = self.client.post(self.rollback_url)
        self.assertEqual(rollback_res.status_code, status.HTTP_200_OK)
        self.block1.refresh_from_db()
        self.assertEqual(self.block1.style_config["title_style"]["font_size_pt"], 15)



class TemplateBlockSyncServiceTestCase(TestCase):
    """Bộ kiểm thử cho service đồng bộ TemplateSubSection sang TemplateBlock."""
    def setUp(self):
        self.template = TemplateSyllabus.objects.create(name="Template Test Sync", version="v1.0")
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template, name="Phần I", code="MAIN_1", position=1
        )
    def test_sync_creates_blocks_for_custom_subsections(self):
        """Kiểm tra khi thêm tiểu mục custom, service tự động tạo TemplateBlock tương ứng."""
        from services.template.template_block_sync_service import TemplateBlockSyncService

        sub1 = TemplateSubSection.objects.create(
            main_section=self.main_sec,
            name="Quy định học phần",
            code="CUSTOM_TEXT_001",
            type="text",
            position=1,
        )
        blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(len(blocks), 1)
        block = blocks[0]
        self.assertEqual(block.name, "Quy định học phần")
        self.assertEqual(block.block_type, "text")
        self.assertEqual(block.config.get("code"), "CUSTOM_TEXT_001")
        self.assertTrue(block.is_active)
        self.assertIn("CUSTOM_TEXT_001", block.xml_template)

    def test_sync_updates_and_soft_deletes_orphans(self):
        """Kiểm tra cập nhật tên block và soft-delete khi subsection bị xóa."""
        from services.template.template_block_sync_service import TemplateBlockSyncService

        sub1 = TemplateSubSection.objects.create(
            main_section=self.main_sec,
            name="Tên cũ",
            code="CUSTOM_TEXT_002",
            type="text",
            position=1,
        )
        TemplateBlockSyncService.sync_blocks_for_template(self.template)

        sub1.name = "Tên mới cập nhật"
        sub1.save()
        blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(blocks[0].name, "Tên mới cập nhật")

        sub1.delete()
        active_blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(len(active_blocks), 0)
        orphaned_block = TemplateBlock.objects.filter(template=self.template, config__code="CUSTOM_TEXT_002").first()
        self.assertIsNotNone(orphaned_block)
        self.assertFalse(orphaned_block.is_active)

    def test_flow_builder_to_style_editor_sync_and_save(self):
        """Kiểm tra toàn bộ luồng: thêm mục ở builder -> block xuất hiện ở style editor -> lưu format thành công."""
        from syllabuses.serializer import TemplateSyllabusSerializer
        from rest_framework.test import APIClient

        payload = {
            "name": self.template.name,
            "version": self.template.version,
            "main_sections": [
                {
                    "id": self.main_sec.id,
                    "name": self.main_sec.name,
                    "code": self.main_sec.code,
                    "position": self.main_sec.position,
                    "sub_sections": [
                        {
                            "name": "Chính sách nộp bài trễ",
                            "code": "CUSTOM_TEXT_POLICY",
                            "type": "text",
                            "position": 1,
                        }
                    ],
                }
            ],
        }
        serializer = TemplateSyllabusSerializer(instance=self.template, data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        block = TemplateBlock.objects.filter(template=self.template, config__code="CUSTOM_TEXT_POLICY").first()
        self.assertIsNotNone(block)
        self.assertEqual(block.name, "Chính sách nộp bài trễ")
        self.assertEqual(block.block_type, "text")

        client = APIClient()
        user = User.objects.create_user(
            username="specialist_test_sync", password="PassWord123!", user_role=User.UserRole.SPECIALIST
        )
        client.force_authenticate(user=user)

        batch_save_url = f"/templates/{self.template.id}/blocks/{block.id}/batch-save/"
        batch_payload = {
            "style_config": {
                "font_name": "Arial",
                "font_size_pt": 12,
                "bold": True,
            }
        }
        response = client.post(batch_save_url, batch_payload, format="json")
        self.assertEqual(response.status_code, 200)

        block.refresh_from_db()
        self.assertEqual(block.style_config.get("font_name"), "Arial")
        self.assertTrue(block.style_config.get("bold"))

    def test_sync_preserves_table_schema_and_selection_attribute_group(self):
        """Kiểm tra sync bảo toàn table_schema và attribute_group_id trong block config."""
        from services.template.template_block_sync_service import TemplateBlockSyncService
        from syllabuses.models import TemplateTableSubSection, TemplateSelectionSubSection

        tbl_sub = TemplateTableSubSection.objects.create(
            main_section=self.main_sec,
            name="Bảng điểm chi tiết",
            code="CUSTOM_TBL_01",
            type="table",
            position=2,
            table_schema={"columns": [{"id": "c1", "headerName": "Cột A", "field": "c1"}], "rows": []},
        )
        sel_sub = TemplateSelectionSubSection.objects.create(
            main_section=self.main_sec,
            name="Hình thức thi",
            code="CUSTOM_SEL_01",
            type="selection",
            position=3,
            attribute_group_id=42,
        )

        blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        tbl_block = next((b for b in blocks if b.code == "CUSTOM_TBL_01"), None)
        sel_block = next((b for b in blocks if b.code == "CUSTOM_SEL_01"), None)

        self.assertIsNotNone(tbl_block)
        self.assertEqual(tbl_block.block_type, "table")
        self.assertIn("columns", tbl_block.config.get("table_schema", {}))

        self.assertIsNotNone(sel_block)
        self.assertEqual(sel_block.block_type, "selection")
        self.assertEqual(sel_block.config.get("attribute_group_id"), 42)

    def test_table_init_preserves_columns_rows_and_first_column_header(self):
        """Kiểm tra TableStrategy.init_syllabus_sub_section bảo toàn đầy đủ columns, rows và firstColumnHeader."""
        from syllabuses.models import (
            TemplateTableSubSection, TableSubSection, Syllabus, MainSection,
            Subject, Credit, Faculty, Lecturer, User
        )
        from syllabuses.strategies import TableStrategy

        test_schema = {
            "firstColumnHeader": "Tiêu đề hàng mẫu",
            "columns": [
                {"id": "c1", "headerName": "Cột 1", "field": "c1"},
                {"id": "c2", "headerName": "Cột 2", "field": "c2"},
            ],
            "rows": [
                {"id": "r1", "rowTitle": "Hàng 1", "c1": "Val 1", "c2": "Val 2"},
                {"id": "r2", "rowTitle": "Hàng 2", "c1": "Val 3", "c2": "Val 4"},
            ],
        }

        tpl_sub = TemplateTableSubSection.objects.create(
            main_section=self.main_sec,
            name="Bảng mẫu chuẩn",
            code="CUSTOM_TBL_FULL",
            type="table",
            position=4,
            table_schema=test_schema,
        )

        faculty = Faculty.objects.create(name="Khoa CNTT Test Table")
        user = User.objects.create_user(username="u_test_tbl", password="123")
        lecturer = Lecturer.objects.create(user=user, faculty=faculty)
        credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=90)
        subject = Subject.objects.create(name="Môn Test Table", code="TBL001", credit=credit)
        syl = Syllabus.objects.create(
            name="Đề cương test bảng",
            template=self.template,
            subject=subject,
            faculty=faculty,
            lecturer=lecturer
        )
        syl_main = MainSection.objects.create(syllabus=syl, code="SEC_TEST", name="Mục test", position=1)

        strategy = TableStrategy()
        table_sub = strategy.init_syllabus_sub_section(tpl_sub, syl_main)

        self.assertIsInstance(table_sub, TableSubSection)
        self.assertEqual(len(table_sub.data.get("columns", [])), 2)
        self.assertEqual(len(table_sub.data.get("rows", [])), 2)
        self.assertEqual(table_sub.data.get("firstColumnHeader"), "Tiêu đề hàng mẫu")
        self.assertEqual(table_sub.data["rows"][0]["c1"], "Val 1")
        self.assertEqual(table_sub.data["rows"][1]["c2"], "Val 4")

    def test_table_serializer_fallback_to_template_rows(self):
        """Kiểm tra TableSubSectionSerializer tự fallback sang template khi data['rows'] rỗng."""
        from syllabuses.models import (
            TemplateTableSubSection, TableSubSection, Syllabus, MainSection,
            Faculty, User, Lecturer, Credit, Subject
        )
        from syllabuses.serializer import TableSubSectionSerializer

        test_schema = {
            "firstColumnHeader": "Tiêu đề hàng mẫu",
            "columns": [{"id": "c1", "headerName": "Cột 1", "field": "c1"}],
            "rows": [{"id": "r1", "rowTitle": "Hàng mẫu 1", "c1": "Nội dung"}],
        }
        TemplateTableSubSection.objects.create(
            main_section=self.main_sec,
            name="Bảng mẫu fallback",
            code="CUSTOM_TBL_FB",
            type="table",
            position=5,
            table_schema=test_schema,
        )
        faculty = Faculty.objects.create(name="Khoa Test FB Table")
        user = User.objects.create_user(username="u_test_fb_tbl", password="123")
        lecturer = Lecturer.objects.create(user=user, faculty=faculty)
        credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=90)
        subject = Subject.objects.create(name="Môn Test FB Table", code="FBTBL01", credit=credit)
        syl = Syllabus.objects.create(
            name="Đề cương test fallback bảng",
            template=self.template,
            subject=subject,
            faculty=faculty,
            lecturer=lecturer,
        )
        syl_main = MainSection.objects.create(syllabus=syl, code="SEC_FB", name="Mục FB", position=1)
        empty_table_sub = TableSubSection.objects.create(
            main_section=syl_main,
            code="CUSTOM_TBL_FB",
            type="table",
            name="Bảng mẫu fallback",
            position=1,
            data={"columns": [{"id": "c1", "field": "c1", "headerName": "Cột 1"}], "rows": []},
            requires_update=True,
        )

        serializer_data = TableSubSectionSerializer(empty_table_sub).data
        schema = serializer_data.get("table_schema", {})
        self.assertEqual(len(schema.get("rows", [])), 1)
        self.assertEqual(schema["rows"][0]["rowTitle"], "Hàng mẫu 1")

    def test_shell_renderer_clears_stray_header_and_adds_page_number_footer(self):
        doc = Document()
        sec0 = doc.sections[0]
        sec0.different_first_page_header_footer = True
        sec0.header.is_linked_to_previous = False
        sec0.header.paragraphs[0].text = "2"

        renderer = ShellDocxRenderer()
        with patch.object(renderer, "_load_shell_doc", return_value=doc):
            rendered_io = renderer.render(template=self.template, syllabus=None)

        out_doc = Document(rendered_io)
        total_secs = len(out_doc.sections)
        self.assertGreaterEqual(total_secs, 1)
        for idx, sec in enumerate(out_doc.sections, start=1):
            self.assertFalse(sec.different_first_page_header_footer)
            header_texts = [p.text.strip() for p in sec.header.paragraphs if p.text.strip()]
            self.assertEqual(header_texts, [])
            self.assertFalse(sec.footer.is_linked_to_previous)
            footer_xml = sec.footer._element.xml
            self.assertIn("Trang ", footer_xml)
            self.assertIn("PAGE", footer_xml)
            self.assertIn("NUMPAGES", footer_xml)
            footer_text = "".join(p.text for p in sec.footer.paragraphs)
            self.assertIn(f"Trang {idx} / {total_secs}", footer_text)

        settings_xml = out_doc.settings.element.xml
        self.assertIn("updateFields", settings_xml)


class TemplateSyncGuardTestCase(TestCase):
    """Kiểm tra chặn sync khi PUT /templates/{id}/ không thay đổi dữ liệu."""

    def setUp(self):
        from syllabuses.models import Faculty, Credit, Subject, TemplateMainSection, TemplateTextSubSection

        self.api_client = APIClient()
        self.admin_user = User.objects.create_superuser(
            username="admin_sync_guard",
            email="sync_guard@test.com",
            password="test_password",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Guard Sync",
            version="v1.0",
            is_active=True,
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template,
            code="MAIN_01",
            name="I. Thông tin chung",
            position=1,
        )
        TemplateTextSubSection.objects.create(
            main_section=self.main_sec,
            code="SUB_01",
            name="1. Mô tả",
            type="text",
            position=1,
            display_mode="input",
            place_holder="1. Mô tả",
        )
        faculty = Faculty.objects.create(name="Khoa Guard Sync")
        lec_user = User.objects.create_user(username="u_nosync", password="123")
        lecturer = Lecturer.objects.create(user=lec_user, faculty=faculty)
        credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        subject = Subject.objects.create(name="Môn Guard Sync", code="NOSYNC01", credit=credit)
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Guard Sync",
            template=self.template,
            subject=subject,
            faculty=faculty,
            lecturer=lecturer,
            revision=1,
        )

    def test_update_template_unchanged_skips_sync_and_revision(self):
        self.api_client.force_authenticate(user=self.admin_user)
        tpl_res = self.api_client.get(f"/templates/{self.template.id}/")
        self.assertEqual(tpl_res.status_code, status.HTTP_200_OK)
        payload = {
            "name": tpl_res.data["name"],
            "version": tpl_res.data["version"],
            "main_sections": tpl_res.data["main_sections"],
        }
        with patch("services.template.synchronize_service.TemplateSyncService.sync") as mock_sync:
            res = self.api_client.put(f"/templates/{self.template.id}/", payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mock_sync.assert_not_called()
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.revision, 1)

    def test_update_template_changed_triggers_sync(self):
        self.api_client.force_authenticate(user=self.admin_user)
        tpl_res = self.api_client.get(f"/templates/{self.template.id}/")
        self.assertEqual(tpl_res.status_code, status.HTTP_200_OK)
        changed_mains = list(tpl_res.data["main_sections"])
        changed_mains[0] = {**changed_mains[0], "name": "Tên Phần Lớn Mới"}
        payload = {
            "name": tpl_res.data["name"],
            "version": tpl_res.data["version"],
            "main_sections": changed_mains,
        }
        with patch("services.template.synchronize_service.TemplateSyncService.sync") as mock_sync:
            res = self.api_client.put(f"/templates/{self.template.id}/", payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mock_sync.assert_called_once_with(self.template)

    def test_text_subsection_defaults_to_textarea_and_syncs_only_own_template(self):
        from syllabuses.models import MainSection, TemplateTextSubSection, TextSubSection
        from services.template.synchronize_service import TemplateSyncService

        old_tpl = TemplateSyllabus.objects.create(name="Template Old Text", version="v1.0", is_active=True)
        old_main = TemplateMainSection.objects.create(template=old_tpl, code="MAIN_01", name="I", position=1)
        TemplateTextSubSection.objects.create(
            main_section=old_main, code="SUB_01", name="1. Mô tả", type="text", position=1, display_mode="input"
        )
        old_syllabus = Syllabus.objects.create(
            name="Đề cương cũ",
            template=old_tpl,
            subject=self.syllabus.subject,
            faculty=self.syllabus.faculty,
            lecturer=self.syllabus.lecturer,
        )
        old_sec = MainSection.objects.create(syllabus=old_syllabus, code="MAIN_01", name="I", position=1)
        old_text = TextSubSection.objects.create(
            main_section=old_sec, code="SUB_01", name="1. Mô tả", type="text", position=1, display_mode="input"
        )

        new_sec = MainSection.objects.create(syllabus=self.syllabus, code="MAIN_01", name="I", position=1)
        new_text = TextSubSection.objects.create(
            main_section=new_sec, code="SUB_01", name="1. Mô tả", type="text", position=1, display_mode="input"
        )

        self.api_client.force_authenticate(user=self.admin_user)
        tpl_res = self.api_client.get(f"/templates/{self.template.id}/")
        mains = list(tpl_res.data["main_sections"])
        mains[0]["sub_sections"][0]["display_mode"] = "textarea"
        mains[0]["sub_sections"].append({
            "name": "2. Mục mới mặc định",
            "code": "CUSTOM_TEXT_NEW",
            "type": "text",
            "position": 2,
            "place_holder": "2. Mục mới mặc định",
        })
        res = self.api_client.put(
            f"/templates/{self.template.id}/",
            {"name": tpl_res.data["name"], "version": tpl_res.data["version"], "main_sections": mains},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        TemplateSyncService.sync(self.template)
        new_text.refresh_from_db()
        old_text.refresh_from_db()
        self.assertEqual(new_text.display_mode, "textarea")
        self.assertEqual(old_text.display_mode, "input")
        created_new = TextSubSection.objects.get(main_section=new_sec, code="CUSTOM_TEXT_NEW")
        self.assertEqual(created_new.display_mode, "textarea")


class SampleSyllabusPreviewTestCase(TestCase):
    """Kiểm thử preview block và template sử dụng sample_syllabus.json độc lập với DB Syllabus."""

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="sample_preview_admin",
            password="AdminPassword123@",
            user_role=User.UserRole.ADMIN,
        )
        self.template = TemplateSyllabus.objects.create(
            name="Sample Preview Template",
            version="v1.0",
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template,
            code="MAIN_SAMPLE",
            name="Phần mẫu",
            position=1,
        )

    def test_sample_syllabus_json_has_no_duplicate_subsections(self):
        from handlers.sample_data import load_sample_syllabus_json

        sample = load_sample_syllabus_json()
        codes = [
            sub.get("code")
            for ms in sample.get("main_sections", [])
            for sub in ms.get("sub_sections", [])
        ]
        self.assertEqual(len(codes), len(set(codes)))
        for expected in [
            "english_title",
            "teaching_methods",
            "sample_custom_table",
            "lecturer_info",
            "credit",
            "requirement_subject",
            "objective_outcomes",
            "course_learning_outcomes",
            "learning_material",
            "assessment_method",
            "teaching_sessions",
        ]:
            self.assertIn(expected, codes)

    def test_preview_blocks_and_template_without_any_db_syllabus(self):
        from handlers.preview_builder import PreviewBuilder
        from syllabuses.models import Syllabus

        Syllabus.objects.all().delete()
        self.assertEqual(Syllabus.objects.count(), 0)

        custom_text = TemplateBlock.objects.create(
            template=self.template,
            code="CUSTOM_TEXT_999",
            name="Mục văn bản mới",
            block_type="text",
            xml_template='<w:p><w:r><w:t>Mục văn bản mới: </w:t></w:r><w:r><w:t>{{CUSTOM_TEXT_999}}</w:t></w:r></w:p>',
            config={"code": "CUSTOM_TEXT_999"},
            position=1,
        )
        custom_sel = TemplateBlock.objects.create(
            template=self.template,
            code="CUSTOM_SELECTION_999",
            name="Mục lựa chọn mới",
            block_type="selection",
            xml_template='<w:p><w:r><w:t>Mục lựa chọn mới: </w:t></w:r><w:r><w:t>{{CUSTOM_SELECTION_999}}</w:t></w:r></w:p>',
            config={"code": "CUSTOM_SELECTION_999"},
            position=2,
        )
        custom_tbl = TemplateBlock.objects.create(
            template=self.template,
            code="CUSTOM_TABLE_999",
            name="Bảng tùy biến mới",
            block_type="table",
            xml_template='<w:p><w:r><w:t>{{TABLE:CUSTOM_TABLE_999}}</w:t></w:r></w:p>',
            config={
                "code": "CUSTOM_TABLE_999",
                "table_code": "CUSTOM_TABLE_999",
                "table_schema": {
                    "columns": [{"id": "c_1", "field": "c_1", "headerName": "Cột A"}],
                    "rows": [{"id": "r_1", "c_1": ""}],
                },
            },
            position=3,
        )
        ref_credit = TemplateBlock.objects.create(
            template=self.template,
            code="credit",
            name="Số tín chỉ",
            block_type="reference",
            xml_template='<w:p><w:r><w:t>{{REF:credit}}</w:t></w:r></w:p>',
            config={"code": "credit", "table_code": "credit", "display_type": "TABLE"},
            position=4,
        )

        text_res = PreviewBuilder.build(custom_text, syllabus=None)
        text_out = "".join(r["text"] for el in text_res["elements"] for r in el.get("runs", []))
        self.assertIn("Nội dung văn bản mẫu", text_out)

        sel_res = PreviewBuilder.build(custom_sel, syllabus=None)
        sel_out = "".join(r["text"] for el in sel_res["elements"] for r in el.get("runs", []))
        self.assertIn("Lựa chọn mẫu 1", sel_out)

        tbl_res = PreviewBuilder.build(custom_tbl, syllabus=None)
        tables = [el for el in tbl_res["elements"] if el.get("type") == "table"]
        self.assertEqual(len(tables), 1)
        self.assertTrue(bool(tables[0]["rows"][1]["cells"][0]["text"]))

        credit_res = PreviewBuilder.build(ref_credit, syllabus=None)
        credit_tables = [el for el in credit_res["elements"] if el.get("type") == "table"]
        self.assertEqual(len(credit_tables), 1)

        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.post(f"/templates/{self.template.id}/preview/", {}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("preview_url", resp.data)

    def test_style_config_patch_with_notify_triggers_notify_and_sync_when_active(self):
        from unittest.mock import patch

        self.template.is_active = True
        self.template.save(update_fields=["is_active"])

        self.client.force_authenticate(user=self.admin_user)
        with patch("services.realtime.notify_service.NotifyService.notify_template_updated") as mock_notify, \
             patch("services.template.synchronize_service.TemplateSyncService.sync") as mock_sync:
            res = self.client.patch(
                f"/templates/{self.template.id}/style-config/",
                {
                    "block_layout": {"label_overrides": {"credit": {"credit_total": "TC"}}},
                    "notify": True,
                    "sync_syllabuses": True,
                },
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            mock_notify.assert_called_once()
            mock_sync.assert_called_once()

    def test_style_config_patch_with_notify_skips_sync_when_draft(self):
        from unittest.mock import patch

        self.template.is_active = False
        self.template.save(update_fields=["is_active"])

        self.client.force_authenticate(user=self.admin_user)
        with patch("services.realtime.notify_service.NotifyService.notify_template_updated") as mock_notify, \
             patch("services.template.synchronize_service.TemplateSyncService.sync") as mock_sync:
            res = self.client.patch(
                f"/templates/{self.template.id}/style-config/",
                {
                    "block_layout": {"label_overrides": {}},
                    "notify": True,
                    "sync_syllabuses": True,
                },
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            mock_notify.assert_not_called()
            mock_sync.assert_not_called()



