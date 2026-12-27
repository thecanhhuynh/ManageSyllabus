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


class TemplateBlockStyleHelpersTestCase(TestCase):
    def test_apply_style_guard_clause_empty_styles(self):
        sample_xml = '<w:p><w:r><w:t>Testing</w:t></w:r></w:p>'
        self.assertEqual(ShellDocxRenderer._apply_style_to_xml(sample_xml, {}, {}), sample_xml)
        self.assertEqual(ShellDocxRenderer._apply_style_to_xml(sample_xml, None, None), sample_xml)
        self.assertEqual(ShellDocxRenderer._apply_style_to_xml("", {"bold": True}), "")

    def test_render_block_with_empty_style_receives_syllabus_body(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="TXT_01",
            name="Text 1",
            block_type="text",
            xml_template="<w:p><w:r><w:t>{{subject_code}}</w:t></w:r></w:p>",
            style_config={},
        )
        block_layout = {
            "named_styles": {
                "SYLLABUS_BODY": {"font_name": "Times New Roman", "font_size_pt": 12}
            }
        }
        renderer._render_block(doc, block, {"subject_code": "IT101"}, block_layout)
        p = doc.paragraphs[-1]
        self.assertIn("IT101", p.text)
        xml = p._p.xml
        self.assertIn('w:ascii="Times New Roman"', xml)
        self.assertIn('<w:sz w:val="24"', xml)

    def test_reference_block_empty_output_no_crash(self):
        renderer = ShellDocxRenderer()
        doc = Document()
        block = TemplateBlock(
            code="non_existent_code",
            name="Empty Ref Block",
            block_type="reference",
            style_config={},
        )
        block_layout = {"named_styles": {}}
        renderer._render_block(doc, block, {}, block_layout, {})
        self.assertEqual(len(doc.paragraphs), 1)
        self.assertEqual(doc.paragraphs[0].text, "Empty Ref Block")



class TemplateBlockPreviewInlineTestCase(TestCase):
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
    def test_preview_inline_api_fallback_when_no_syllabus(self):
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.text_block.id}/preview-inline/"
        with patch("syllabuses.models.Syllabus.objects.first", return_value=None):
            res = self.client.post(url, {}, format="json")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(res.data["block_code"], "test_text")
            para = res.data["elements"][0]
            runs_text = "".join(r["text"] for r in para["runs"])
            self.assertIn("Data Structures and Algorithms", runs_text)

    def test_preview_inline_no_custom_columns(self):
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/preview-inline/"
        res = self.client.post(url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        tables = [el for el in res.data.get("elements", []) if el.get("type") == "table"]
        self.assertEqual(len(tables), 1)
        table = tables[0]
        self.assertEqual(len(table["rows"][0]["cells"]), 4)

    def test_batch_save_limit_exceeded_atomic_rollback(self):
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {"title_style": {"italic": True}},
            "new_custom_columns": [
                {"column_label": f"Col {i}", "column_type": "text"} for i in range(11)
            ],
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Vượt quá giới hạn 10 cột", res.data["error"])

        self.assertEqual(
            CustomColumn.objects.filter(template=self.template, table_code="credit").count(), 0
        )

    def test_batch_save_wrong_template_returns_404(self):
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/9999/blocks/{self.credit_block.id}/batch-save/"
        res = self.client.post(url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)



class MainSectionStyleTestCase(TestCase):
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
    def test_update_main_section_style_invalid_data(self):
        self.client.force_authenticate(user=self.admin)
        url = f"/templates/{self.template.id}/main-sections/{self.main_sec.id}/style/"
        res = self.client.patch(url, {"style_config": "not-a-dict"}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)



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
    def test_upload_logo_invalid_extension(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        file = SimpleUploadedFile(
            "malicious.exe", b"binarycontent", content_type="application/octet-stream"
        )
        res = self.client.post(self.url, {"logo": file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Định dạng không hỗ trợ", res.data.get("error", ""))

    def test_upload_logo_no_file(self):
        res = self.client.post(self.url, {}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Thiếu file logo", res.data.get("error", ""))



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
    def test_dry_run_returns_affected_no_db_change(self):
        payload = {
            "scope": "all",
            "spacing": {"line_spacing": 1.5, "space_after_pt": 6},
            "dry_run": True,
        }
        res = self.client.post(self.url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data.get("dry_run"))
        self.assertEqual(res.data.get("updated_count"), 2)
        self.assertEqual(len(res.data.get("affected_blocks")), 2)

        self.block1.refresh_from_db()
        self.assertEqual(self.block1.style_config["content_style"]["line_spacing"], 1.0)
        self.assertNotIn("space_after_pt", self.block1.style_config["content_style"])

    def test_bulk_style_rejects_invalid_keys_and_empty_payload(self):
        res_empty = self.client.post(self.url, {"scope": "all"}, format="json")
        self.assertEqual(res_empty.status_code, status.HTTP_400_BAD_REQUEST)

        res_bad = self.client.post(
            self.url,
            {"scope": "all", "content_style": {"unknown_attr": 123}},
            format="json",
        )
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)


