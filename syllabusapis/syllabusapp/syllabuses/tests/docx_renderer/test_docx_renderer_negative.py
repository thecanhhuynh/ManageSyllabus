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
    def test_init_raises_on_empty_bytes(self):
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        with self.assertRaises(ValueError):
            BlockStyleDocxRenderer(b'')

    def test_render_raises_on_empty_syllabus(self):
        from handlers.block_style_renderer import BlockStyleDocxRenderer
        renderer = BlockStyleDocxRenderer(b'some bytes')
        with self.assertRaises(ValueError):
            renderer.render(None)



class TestBlockStyleValidator(TestCase):
    """Kiểm thử schema validation trong handlers.block_style_validator."""
    def test_invalid_display_type(self):
        from handlers.block_style_validator import get_default_block_layout, validate_block_layout
        layout = get_default_block_layout()
        layout['section_display_types']['CREDITS'] = 'INVALID_TYPE'
        err = validate_block_layout(layout)
        self.assertIsNotNone(err)
        self.assertIn("chỉ nhận dạng Bảng hoặc Văn bản", err)

    def test_invalid_symbol_style(self):
        from handlers.block_style_validator import get_default_block_layout, validate_block_layout
        layout = get_default_block_layout()
        layout['symbol_style'] = 'TRIANGLE'
        err = validate_block_layout(layout)
        self.assertIsNotNone(err)
        self.assertIn("chỉ nhận dạng Ô đánh dấu hoặc Nút chọn tròn", err)

    def test_missing_required_styles_returns_clear_vietnamese_message(self):
        from handlers.block_style_validator import validate_block_layout
        layout = {
            "named_styles": {
                "SYLLABUS_TITLE": {"word_style_id": "Title", "alignment": "CENTER"},
            },
        }
        err = validate_block_layout(layout)
        self.assertIsNotNone(err)
        self.assertIn("Không thể ban hành đề cương mẫu", err)
        self.assertIn("Nội dung văn bản", err)
        self.assertIn("Tiêu đề mục chính", err)
        self.assertNotIn("SYLLABUS_BODY", err)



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
    def test_build_data_context_with_null_and_empty(self):
        from handlers.data_mapper import _build_data_context
        self.assertEqual(_build_data_context(None), {})
        self.assertEqual(_build_data_context({}), {"SYLLABUS_NAME": "", "SYLLABUS_ID": "", "STATUS": ""})


