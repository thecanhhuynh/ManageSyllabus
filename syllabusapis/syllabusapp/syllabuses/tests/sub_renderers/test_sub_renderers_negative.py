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


class TestSubRenderersNegative(TestCase):
    def test_requirement_renderer_empty_and_three_subjects(self):
        from docx import Document
        from handlers.renderers.complex.requirement_renderer import RequirementSubRenderer

        doc = Document()
        tbl = doc.add_table(rows=2, cols=3)
        tbl.rows[0].cells[0].text = "STT/No."
        tbl.rows[0].cells[1].text = "Môn học điều kiện/ Requirements"
        tbl.rows[0].cells[2].text = "Mã môn học/Code"
        tbl.rows[1].cells[0].text = "1."
        tbl.rows[1].cells[1].text = "Môn cũ"
        tbl.rows[1].cells[2].text = "OLD"

        renderer = RequirementSubRenderer()

        sub_empty = {"code": "requirement_subject", "reference_data": []}
        renderer.render(doc, sub_empty, {})
        self.assertEqual(len(tbl.rows), 2)
        self.assertEqual(tbl.rows[1].cells[0].text, "1")
        self.assertIn("Không có", tbl.rows[1].cells[1].text)

        sub_3 = {
            "code": "requirement_subject",
            "reference_data": [
                {"subject_name": "Nhập môn Lập trình", "subject_code": "PRG101", "requirement_type": {"name": "Tiên quyết"}},
                {"subject_name": "Cơ sở dữ liệu", "subject_code": "DBM201", "requirement_type": {"name": "Học trước"}},
                {"subject_name": "Phát triển web", "subject_code": "WEB101", "requirement_type": {"name": "Song hành"}},
            ],
        }
        renderer.render(doc, sub_3, {})
        self.assertEqual(len(tbl.rows), 4)
        self.assertEqual(tbl.rows[1].cells[0].text, "1")
        self.assertIn("Nhập môn Lập trình", tbl.rows[1].cells[1].text)
        self.assertEqual(tbl.rows[1].cells[2].text, "PRG101")
        self.assertEqual(tbl.rows[2].cells[0].text, "2")
        self.assertIn("Cơ sở dữ liệu", tbl.rows[2].cells[1].text)
        self.assertEqual(tbl.rows[2].cells[2].text, "DBM201")
        self.assertEqual(tbl.rows[3].cells[0].text, "3")
        self.assertIn("Phát triển web", tbl.rows[3].cells[1].text)
        self.assertEqual(tbl.rows[3].cells[2].text, "WEB101")



class TextSubRendererTestCase(TestCase):
    def setUp(self):
        from handlers.renderers.simple.text_renderer import TextSubRenderer
        self.renderer = TextSubRenderer()
    def test_render_exits_early_when_content_or_doc_empty(self):
        doc = Document()
        self.renderer.render(doc, {"type": "text", "content": ""}, {"dummy": True})
        self.assertEqual(len(doc.paragraphs), 0)


