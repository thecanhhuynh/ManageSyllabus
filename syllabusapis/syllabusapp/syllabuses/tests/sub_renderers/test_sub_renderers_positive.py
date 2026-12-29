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


class TestSubRenderers(TestCase):
    def test_clo_renderer_clones_correct_number_of_rows(self):
        from docx import Document
        from handlers.renderers.complex.clo_renderer import CLOSubRenderer

        doc = Document()
        tbl = doc.add_table(rows=2, cols=3)
        tbl.rows[0].cells[0].text = "Mục tiêu môn học"
        tbl.rows[0].cells[1].text = "CĐR môn học (CLO)"
        tbl.rows[0].cells[2].text = "Mô tả CĐR"
        tbl.rows[1].cells[0].text = "CO1"
        tbl.rows[1].cells[1].text = "CLO1"
        tbl.rows[1].cells[2].text = "Mô tả cũ"

        sub_clos = {
            "code": "course_learning_outcomes",
            "reference_data": [
                {
                    "id": 1,
                    "clos": [
                        {"content": "CLO 1 nội dung"},
                        {"content": "CLO 2 nội dung"},
                        {"content": "CLO 3 nội dung"},
                        {"content": "CLO 4 nội dung"},
                    ],
                },
                {
                    "id": 2,
                    "clos": [
                        {"content": "CLO 5 nội dung"},
                        {"content": "CLO 6 nội dung"},
                    ],
                },
            ],
        }
        renderer = CLOSubRenderer()
        renderer.render(doc, sub_clos, {})

        self.assertEqual(len(tbl.rows), 7)
        self.assertEqual(tbl.rows[1].cells[1].text, "CLO1")
        self.assertEqual(tbl.rows[4].cells[1].text, "CLO4")
        self.assertEqual(tbl.rows[5].cells[1].text, "CLO5")
        self.assertEqual(tbl.rows[6].cells[1].text, "CLO6")

    def test_schedule_renderer_distinguishes_groups(self):
        from docx import Document
        from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer

        doc = Document()
        p_morning = doc.add_paragraph("Kế hoạch học tập - Lớp buổi sáng")
        tbl_morning = doc.add_table(rows=2, cols=3)
        tbl_morning.rows[0].cells[0].text = "Buổi"
        tbl_morning.rows[0].cells[1].text = "Nội dung"
        tbl_morning.rows[0].cells[2].text = "CLO"

        p_evening = doc.add_paragraph("Kế hoạch học tập - Lớp buổi tối")
        tbl_evening = doc.add_table(rows=2, cols=3)
        tbl_evening.rows[0].cells[0].text = "Buổi"
        tbl_evening.rows[0].cells[1].text = "Nội dung"
        tbl_evening.rows[0].cells[2].text = "CLO"

        p_practice = doc.add_paragraph("Kế hoạch học tập - Thực hành")
        tbl_practice = doc.add_table(rows=2, cols=3)
        tbl_practice.rows[0].cells[0].text = "Buổi"
        tbl_practice.rows[0].cells[1].text = "Nội dung"
        tbl_practice.rows[0].cells[2].text = "CLO"

        sub_schedule = {
            "code": "teaching_sessions",
            "reference_data": [
                {"session_no": 1, "content": "Nội dung sáng 1", "schedule_group": {"name": "Lớp buổi sáng"}},
                {"session_no": 2, "content": "Nội dung sáng 2", "schedule_group": {"name": "Lớp buổi sáng"}},
                {"session_no": 1, "content": "Nội dung tối 1", "schedule_group": {"name": "Lớp buổi tối"}},
                {"session_no": 1, "content": "Nội dung thực hành 1", "schedule_group": {"name": "Thực hành"}},
            ],
        }

        renderer = ScheduleSubRenderer()
        renderer.render(doc, sub_schedule, {})

        self.assertEqual(len(tbl_morning.rows), 3)
        self.assertIn("Nội dung sáng 1", tbl_morning.rows[1].cells[1].text)
        self.assertIn("Nội dung sáng 2", tbl_morning.rows[2].cells[1].text)

        self.assertEqual(len(tbl_evening.rows), 2)
        self.assertIn("Nội dung tối 1", tbl_evening.rows[1].cells[1].text)

        self.assertEqual(len(tbl_practice.rows), 2)
        self.assertIn("Nội dung thực hành 1", tbl_practice.rows[1].cells[1].text)

    def test_schedule_renderer_11_columns_and_total(self):
        from docx import Document
        from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer

        doc = Document()
        doc.add_paragraph("Kế hoạch học tập - Lớp buổi sáng")
        tbl = doc.add_table(rows=6, cols=11)
        for r in range(4):
            tbl.rows[r].cells[0].text = "Header"
        tbl.rows[4].cells[0].text = "(1)"
        tbl.rows[4].cells[1].text = "(2)"
        tbl.rows[4].cells[2].text = "(3)"
        tbl.rows[4].cells[3].text = "(4)"
        tbl.rows[4].cells[5].text = "(5)"
        tbl.rows[4].cells[7].text = "(6)"
        tbl.rows[4].cells[9].text = "(7)"
        tbl.rows[4].cells[10].text = "(8)"
        tbl.rows[5].cells[0].text = "Tổng cộng/Total"

        sub_schedule = {
            "code": "teaching_sessions",
            "reference_data": [
                {
                    "schedule_group": {"name": "Lớp buổi sáng"},
                    "teaching_sessions": [
                        {
                            "session_no": 1,
                            "content": "Chương 1. Tổng quan",
                            "course_learning_outcomes": [{"position": 1}, {"position": 2}],
                            "session_activities": [
                                {
                                    "activity_type": {"id": 1, "name": "Hoạt động trên lớp (Offline)"},
                                    "content": "Thuyết giảng",
                                    "hours": 10,
                                },
                                {
                                    "activity_type": {"id": 2, "name": "Hoạt động trực tuyến (Online)"},
                                    "content": "",
                                    "hours": 0,
                                },
                                {
                                    "activity_type": {"id": 3, "name": "Tự học (Self-study)"},
                                    "content": "Xem bài giảng LMS",
                                    "hours": 11,
                                },
                            ],
                            "assessments": [{"name": "A2.1"}, {"name": "A3.1"}],
                            "learning_materials": [{"name": "1"}, {"name": "2"}],
                        },
                        {
                            "session_no": 2,
                            "content": "Chương 2. Mẫu kiến tạo",
                            "course_learning_outcomes": [{"position": 3}],
                            "session_activities": [
                                {
                                    "activity_type": {"id": 1, "name": "Hoạt động trên lớp (Offline)"},
                                    "content": "Thực hành",
                                    "hours": 10,
                                },
                                {
                                    "activity_type": {"id": 2, "name": "Hoạt động trực tuyến (Online)"},
                                    "content": "",
                                    "hours": 0,
                                },
                                {
                                    "activity_type": {"id": 3, "name": "Tự học (Self-study)"},
                                    "content": "Làm trắc nghiệm",
                                    "hours": 12,
                                },
                            ],
                            "assessments": [{"name": "A2.1"}],
                            "learning_materials": [{"name": "1"}],
                        },
                    ],
                }
            ],
        }

        renderer = ScheduleSubRenderer()
        renderer.render(doc, sub_schedule, {})

        self.assertEqual(len(tbl.rows), 8)
        self.assertEqual(tbl.rows[5].cells[0].text, "1")
        self.assertEqual(tbl.rows[5].cells[1].text, "Chương 1. Tổng quan")
        self.assertIn("1\n2", tbl.rows[5].cells[2].text)
        self.assertEqual(tbl.rows[5].cells[3].text, "Xem bài giảng LMS")
        self.assertEqual(tbl.rows[5].cells[4].text, "11")
        self.assertEqual(tbl.rows[5].cells[5].text, "Thuyết giảng")
        self.assertEqual(tbl.rows[5].cells[6].text, "10")
        self.assertIn("A2.1\nA3.1", tbl.rows[5].cells[9].text)
        self.assertEqual(tbl.rows[5].cells[10].text, "[1][2]")

        self.assertIn("Tổng cộng", tbl.rows[7].cells[0].text)
        self.assertEqual(tbl.rows[7].cells[4].text, "23")
        self.assertEqual(tbl.rows[7].cells[6].text, "20")

    def test_schedule_renderer_landscape_section(self):
        from docx import Document
        from docx.enum.section import WD_ORIENT
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        doc.add_paragraph("Nội dung mục trước")
        block = TemplateBlock(code="teaching_sessions", name="Kế hoạch giảng dạy chi tiết", block_type="reference")
        sub_map = {
            "teaching_sessions": {
                "code": "teaching_sessions",
                "reference_data": [
                    {"session_no": 1, "content": "Bài 1", "schedule_group": {"name": "Lớp buổi sáng"}},
                ],
            }
        }
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=sub_map)
        doc.add_paragraph("Nội dung mục sau")

        self.assertGreaterEqual(len(doc.sections), 3)
        self.assertEqual(doc.sections[0].orientation, WD_ORIENT.PORTRAIT)
        self.assertEqual(doc.sections[1].orientation, WD_ORIENT.LANDSCAPE)
        self.assertEqual(doc.sections[2].orientation, WD_ORIENT.PORTRAIT)
        self.assertAlmostEqual(doc.sections[1].page_width.mm, 297, delta=1)
        self.assertAlmostEqual(doc.sections[1].page_height.mm, 210, delta=1)

    def test_schedule_renderer_custom_columns(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="teaching_sessions", name="Kế hoạch giảng dạy chi tiết", block_type="reference")
        sub_map = {
            "teaching_sessions": {
                "code": "teaching_sessions",
                "reference_data": [
                    {"session_no": 1, "content": "Bài 1", "schedule_group": {"name": "Lớp buổi sáng"}},
                    {"session_no": 2, "content": "Bài 2", "schedule_group": {"name": "Lớp buổi sáng"}},
                ],
            }
        }
        custom_cols = [
            {"column_key": "custom_teaching_sessions_001", "column_label": "Ghi chú GV", "column_type": "text", "default_value": "Lưu ý"},
        ]
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=sub_map, custom_columns=custom_cols)

        self.assertGreater(len(doc.tables), 0)
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.columns), 12)
        self.assertEqual(tbl.rows[0].cells[11].text, "Ghi chú GV")
        self.assertEqual(tbl.rows[3].cells[11].text, "(12)")
        self.assertEqual(tbl.rows[4].cells[11].text, "Lưu ý")
        self.assertEqual(tbl.rows[5].cells[11].text, "Lưu ý")
        self.assertEqual(tbl.rows[6].cells[11].text, "x")

    def test_cell_alignments_override_table_and_column(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from handlers.docx_renderer.style_manager import StyleManager

        doc = Document()
        tbl = doc.add_table(rows=3, cols=3)
        for r in range(3):
            for c in range(3):
                tbl.cell(r, c).text = f"Cell {r},{c}"

        block = TemplateBlock(
            code="test_table",
            name="Bảng kiểm thử",
            block_type="table",
            config={
                "column_styles": {
                    "0": {"alignment": "LEFT"},
                    "1": {"alignment": "CENTER"},
                },
                "cell_alignments": {
                    "0,0": "RIGHT",
                    "2,1": "JUSTIFY",
                    "-1,2": "RIGHT",
                },
            },
        )
        content_style = {"alignment": "LEFT"}
        StyleManager._format_single_table(tbl, block, None, content_style=content_style)

        self.assertEqual(tbl.cell(0, 0).paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.RIGHT)
        self.assertEqual(tbl.cell(1, 0).paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.LEFT)
        self.assertEqual(tbl.cell(1, 1).paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertEqual(tbl.cell(2, 1).paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertEqual(tbl.cell(2, 2).paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.RIGHT)



class CLOPLOMatrixSubRendererTestCase(TestCase):
    def test_render_matrix_complete_structure(self):
        from docx import Document
        from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
        from handlers.preview_builder import PreviewBuilder

        doc = Document()
        renderer = CLOPLOMatrixSubRenderer()
        sub_section = {
            "type": "reference",
            "code": "course_learning_outcomes",
            "reference_data": [
                {
                    "clos": [
                        {
                            "content": "CLO 1 description",
                            "plos": [{"plo_id": 4, "rating": 4}],
                        },
                        {
                            "content": "CLO 2 description",
                            "plos": [{"plo_id": 5, "rating": 5}],
                        },
                    ]
                }
            ],
        }
        renderer.render(doc, sub_section, {})

        has_title = any(
            "ma trận tích hợp giữa chuẩn đầu ra của môn học và chuẩn đầu ra của chương trình đào tạo" in p.text.lower()
            for p in doc.paragraphs
        )
        self.assertTrue(has_title)
        self.assertEqual(len(doc.tables), 2)
        matrix_tbl, legend_tbl = doc.tables[0], doc.tables[1]

        header_texts = [c.text.strip() for c in matrix_tbl.rows[0].cells]
        self.assertEqual(header_texts[0], "CLOs")
        self.assertIn("PLO.4", header_texts)
        self.assertIn("PLO.5", header_texts)

        self.assertEqual(matrix_tbl.rows[1].cells[0].text.strip(), "1")
        self.assertEqual(matrix_tbl.rows[2].cells[0].text.strip(), "2")

        self.assertEqual(legend_tbl.rows[0].cells[0].text.strip(), "1: Không đáp ứng")
        self.assertEqual(legend_tbl.rows[0].cells[1].text.strip(), "4: Đáp ứng nhiều")

        from docx.enum.table import WD_TABLE_ALIGNMENT

        elements = PreviewBuilder._serialize_body(doc._body._element)
        tbl_elements = [el for el in elements if el["type"] == "table"]
        self.assertEqual(len(tbl_elements), 2)
        self.assertFalse(tbl_elements[0].get("is_legend", False))
        self.assertTrue(tbl_elements[0].get("is_matrix", False))
        self.assertEqual(tbl_elements[0].get("alignment"), "CENTER")
        self.assertTrue(tbl_elements[1].get("is_legend", False))
        self.assertTrue(tbl_elements[1].get("borderless", False))
        self.assertFalse(tbl_elements[1].get("is_matrix", False))
        self.assertIsNotNone(matrix_tbl.rows[0].cells[0].width)
        self.assertEqual(matrix_tbl.alignment, WD_TABLE_ALIGNMENT.CENTER)
        self.assertEqual(legend_tbl.alignment, WD_TABLE_ALIGNMENT.CENTER)
        self.assertEqual(tbl_elements[1].get("alignment"), "CENTER")



class AssessmentSubRendererTestCase(TestCase):
    def test_render_assessment_structure_and_omit_number_row(self):
        from docx import Document
        from handlers.renderers.complex.assessment_renderer import AssessmentSubRenderer
        from handlers.preview_builder import PreviewBuilder

        doc = Document()
        renderer = AssessmentSubRenderer()
        sub_section = {
            "type": "reference",
            "code": "assessment_method",
            "reference_data": [
                {
                    "type_assessment": {"id": 1, "name": "Đánh giá quá trình/Formative assessment"},
                    "assessment_methods": [
                        {
                            "name": "A.1.1",
                            "time": "",
                            "course_learning_outcomes": [],
                            "weight": None,
                        }
                    ],
                },
                {
                    "type_assessment": {"id": 2, "name": "Đánh giá giữa kỳ/Mid-term assessment"},
                    "assessment_methods": [
                        {
                            "name": "Bài tập lớn và vấn đáp",
                            "time": "Nhận đề tài tuần thứ 3...",
                            "course_learning_outcomes": [{"id": 3, "position": 3}, {"id": 4, "position": 4}],
                            "weight": 40,
                        }
                    ],
                },
            ],
        }
        renderer.render(doc, sub_section, {})

        self.assertEqual(len(doc.tables), 1)
        tbl = doc.tables[0]
        headers = [c.text.strip().replace("\n", " ") for c in tbl.rows[0].cells]
        self.assertIn("Thành phần đánh giá/Type of assessment", headers[0])
        self.assertIn("Bài đánh giá", headers[1])
        self.assertIn("Thời điểm", headers[2])
        self.assertIn("CĐR môn học/CLOs", headers[3])
        self.assertIn("Tỷ lệ %", headers[4])

        row_1_col_0 = tbl.rows[1].cells[0].text.strip()
        self.assertNotEqual(row_1_col_0, "(1)")
        self.assertIn("A1. Đánh giá quá trình", row_1_col_0)

        row_2_col_1 = tbl.rows[2].cells[1].text.strip()
        self.assertEqual(row_2_col_1, "Tổng cộng")

        row_3_col_0 = tbl.rows[3].cells[0].text.strip()
        self.assertIn("A2. Đánh giá giữa kỳ", row_3_col_0)
        row_3_col_1 = tbl.rows[3].cells[1].text.strip()
        self.assertIn("A.2.1. Bài tập lớn và vấn đáp", row_3_col_1)
        row_3_col_4 = tbl.rows[3].cells[4].text.strip()
        self.assertEqual(row_3_col_4, "40%")

        row_4_col_1 = tbl.rows[4].cells[1].text.strip()
        self.assertEqual(row_4_col_1, "Tổng cộng")
        row_4_col_4 = tbl.rows[4].cells[4].text.strip()
        self.assertEqual(row_4_col_4, "40%")

        elements = PreviewBuilder._serialize_body(doc._body._element)
        tbl_elements = [el for el in elements if el["type"] == "table"]
        self.assertEqual(len(tbl_elements), 1)
        ser_tbl = tbl_elements[0]
        self.assertEqual(ser_tbl["rows"][1]["cells"][0]["rowspan"], 2)
        self.assertEqual(ser_tbl["rows"][3]["cells"][0]["rowspan"], 2)



class TextSubRendererTestCase(TestCase):
    def setUp(self):
        from handlers.renderers.simple.text_renderer import TextSubRenderer
        self.renderer = TextSubRenderer()
    def test_can_render_validates_type_and_code(self):
        self.assertTrue(self.renderer.can_render({"type": "text", "code": "custom_001"}))
        self.assertTrue(self.renderer.can_render({"type": "text", "code": "subject_name_vi"}))
        self.assertTrue(self.renderer.can_render({"type": "text", "name": "Chính sách mới"}))
        self.assertFalse(self.renderer.can_render({"type": "table"}))
        self.assertFalse(self.renderer.can_render("not_a_dict"))

    def test_render_updates_existing_paragraph_with_colon(self):
        doc = Document()
        p = doc.add_paragraph("Tên môn học tiếng Việt: [Chưa có]")
        sub_section = {
            "type": "text",
            "code": "subject_name_vi",
            "name": "Tên môn học tiếng Việt",
            "content": "Kiến trúc phần mềm",
        }
        self.renderer.render(doc, sub_section, {"dummy": True})
        self.assertEqual(p.text, "Tên môn học tiếng Việt: Kiến trúc phần mềm")

    def test_render_updates_existing_paragraph_with_placeholder(self):
        doc = Document()
        p = doc.add_paragraph("Môn học: {{custom_code}}")
        sub_section = {
            "type": "text",
            "code": "custom_code",
            "content": "An toàn thông tin",
        }
        self.renderer.render(doc, sub_section, {"dummy": True})
        self.assertEqual(p.text, "Môn học: An toàn thông tin")

    def test_render_appends_new_paragraph_for_custom_section(self):
        doc = Document()
        sub_section = {
            "type": "text",
            "code": "policy_note",
            "name": "Chính sách học phần",
            "position": 5,
            "content": "Đi học đầy đủ 80%",
        }
        self.renderer.render(doc, sub_section, {"dummy": True})
        self.assertEqual(len(doc.paragraphs), 1)
        p = doc.paragraphs[0]
        self.assertEqual(p.text, "5. Chính sách học phần: Đi học đầy đủ 80%")
        self.assertTrue(p.runs[0].bold)
        self.assertEqual(p.runs[0].text, "5. Chính sách học phần: ")
        self.assertEqual(p.runs[1].text, "Đi học đầy đủ 80%")



class SelectionSubRendererTestCase(TestCase):
    def setUp(self):
        from handlers.renderers.simple.selection_renderer import SelectionSubRenderer
        self.renderer = SelectionSubRenderer()
    def test_can_render_validates_type(self):
        self.assertTrue(self.renderer.can_render({"type": "selection", "code": "custom_sel"}))
        self.assertTrue(self.renderer.can_render({"type": "selection", "code": "teaching_methods"}))
        self.assertFalse(self.renderer.can_render({"type": "text"}))

    def test_render_updates_existing_paragraph_for_custom_selection(self):
        doc = Document()
        p = doc.add_paragraph("Ngôn ngữ giảng dạy: [Mặc định]")
        sub_section = {
            "type": "selection",
            "name": "Ngôn ngữ giảng dạy",
            "code": "language",
            "selected_values": [{"name_value": "Tiếng Anh"}, {"name_value": "Tiếng Việt"}],
        }
        self.renderer.render(doc, sub_section, {"dummy": True})
        self.assertEqual(p.text, "Ngôn ngữ giảng dạy: Tiếng Anh, Tiếng Việt")

    def test_render_appends_new_paragraph_for_custom_selection(self):
        doc = Document()
        sub_section = {
            "type": "selection",
            "name": "Hình thức đánh giá",
            "code": "custom_exam_type",
            "position": 4,
            "selected_values": [{"name_value": "Trắc nghiệm"}],
        }
        self.renderer.render(doc, sub_section, {"dummy": True})
        self.assertEqual(len(doc.paragraphs), 1)
        p = doc.paragraphs[0]
        self.assertEqual(p.text, "4. Hình thức đánh giá: Trắc nghiệm")
        self.assertTrue(p.runs[0].bold)



class TableSubRendererTestCase(TestCase):
    def setUp(self):
        from handlers.renderers.simple.table_renderer import TableSubRenderer
        self.renderer = TableSubRenderer()
    def test_can_render_validates_type(self):
        self.assertTrue(self.renderer.can_render({"type": "table", "code": "custom_table"}))
        self.assertFalse(self.renderer.can_render({"type": "text"}))

    def test_render_creates_table_from_schema(self):
        doc = Document()
        sub_section = {
            "type": "table",
            "name": "Bảng phân bổ thời gian",
            "position": 3,
            "table_schema": {
                "columns": [
                    {"id": "col1", "headerName": "Tuần", "field": "col1"},
                    {"id": "col2", "headerName": "Chủ đề", "field": "col2"},
                ],
                "rows": [
                    {"col1": "Tuần 1", "col2": "Giới thiệu chung"},
                    {"col1": "Tuần 2", "col2": "Cơ sở dữ liệu"},
                ],
            },
        }
        self.renderer.render(doc, sub_section, {"dummy": True})

        self.assertEqual(len(doc.paragraphs), 1)
        self.assertEqual(doc.paragraphs[0].text, "3. Bảng phân bổ thời gian")
        self.assertTrue(doc.paragraphs[0].runs[0].bold)

        self.assertEqual(len(doc.tables), 1)
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.rows), 3)
        self.assertEqual(len(tbl.columns), 2)
        self.assertEqual(tbl.rows[0].cells[0].text, "Tuần")
        self.assertEqual(tbl.rows[0].cells[1].text, "Chủ đề")
        self.assertEqual(tbl.rows[1].cells[0].text, "Tuần 1")
        self.assertEqual(tbl.rows[1].cells[1].text, "Giới thiệu chung")

    def test_dynamic_table_includes_row_title(self):
        from handlers.docx_renderer.block_processor import BlockProcessor
        doc = Document()
        schema = {
            "firstColumnHeader": "Tiêu đề hàng",
            "columns": [
                {"id": "c1", "headerName": "Cột 1", "field": "c1"},
                {"id": "c2", "headerName": "Cột 2", "field": "c2"},
            ],
            "rows": [
                {"rowTitle": "Hàng 1", "c1": "Dữ liệu 1", "c2": "Dữ liệu 2"},
            ],
        }
        table = BlockProcessor._create_dynamic_table(doc, schema, {})
        self.assertIsNotNone(table)
        self.assertEqual(len(table.columns), 3)
        self.assertEqual(table.rows[0].cells[0].text, "Tiêu đề hàng")
        self.assertEqual(table.rows[0].cells[1].text, "Cột 1")
        self.assertEqual(table.rows[0].cells[2].text, "Cột 2")
        self.assertEqual(table.rows[1].cells[0].text, "Hàng 1")
        self.assertEqual(table.rows[1].cells[1].text, "Dữ liệu 1")
        self.assertEqual(table.rows[1].cells[2].text, "Dữ liệu 2")



class MergedTableCellAlignmentTestCase(TestCase):
    def test_merged_cell_alignment_not_overwritten_by_continuation_rows(self):
        from handlers.docx_renderer.style_manager import StyleManager
        doc = Document()
        table = doc.add_table(rows=4, cols=2)
        table.rows[0].cells[0].text = "Header 1"
        table.rows[0].cells[1].text = "Header 2"
        table.rows[1].cells[0].text = "CO1"
        table.rows[1].cells[1].text = "CLO1.1"
        table.rows[2].cells[0].text = "CO1"
        table.rows[2].cells[1].text = "CLO1.2"
        table.rows[3].cells[0].text = "CO2"
        table.rows[3].cells[1].text = "CLO2.1"

        table.cell(1, 0).merge(table.cell(2, 0))

        header_style = {"alignment": "CENTER"}
        body_style = {"alignment": "JUSTIFY"}
        cell_alignments = {"1,0": "CENTER"}

        StyleManager._apply_styles_to_table_cells(
            table, header_style, body_style, {}, ["co", "clo"], False, cell_alignments
        )

        p1 = table.rows[1].cells[0].paragraphs[0]._p
        jc1 = p1.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr/{http://schemas.openxmlformats.org/wordprocessingml/2006/main}jc")
        valign1 = table.rows[1].cells[0]._tc.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tcPr/{http://schemas.openxmlformats.org/wordprocessingml/2006/main}vAlign")
        self.assertIsNotNone(jc1)
        self.assertEqual(jc1.attrib.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"), "center")
        self.assertIsNotNone(valign1)
        self.assertEqual(valign1.attrib.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"), "center")

        p3 = table.rows[3].cells[0].paragraphs[0]._p
        jc3 = p3.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr/{http://schemas.openxmlformats.org/wordprocessingml/2006/main}jc")
        self.assertIsNotNone(jc3)
        self.assertEqual(jc3.attrib.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"), "both")



class CLOPLOMatrixFormattingTestCase(TestCase):
    def test_matrix_table_cells_centered_and_widths_preserved(self):
        from handlers.docx_renderer.style_manager import StyleManager
        from docx import Document
        from docx.enum.table import WD_TABLE_ALIGNMENT

        doc = Document()
        table = doc.add_table(rows=3, cols=3)
        table.rows[0].cells[0].text = "CLOs"
        table.rows[0].cells[1].text = "PLO.1"
        table.rows[0].cells[2].text = "PLO.2"
        table.rows[1].cells[0].text = "1"
        table.rows[1].cells[1].text = "3"
        table.rows[1].cells[2].text = "5"
        table.rows[2].cells[0].text = "2"
        table.rows[2].cells[1].text = "2"
        table.rows[2].cells[2].text = "1"

        header_style = {"alignment": "CENTER"}
        body_style = {"alignment": "JUSTIFY"}

        self.assertTrue(StyleManager._is_matrix_table(table))
        StyleManager._format_matrix_table(table, header_style, body_style)

        self.assertEqual(table.alignment, WD_TABLE_ALIGNMENT.CENTER)
        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        for r in table.rows:
            for c in r.cells:
                p_jc = c.paragraphs[0]._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc") if c.paragraphs else None
                self.assertIsNotNone(p_jc)
                self.assertEqual(p_jc.attrib.get(f"{{{w_ns}}}val"), "center")

    def test_matrix_title_centered_and_legend_formatted(self):
        from docx import Document
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
        from handlers.docx_renderer.style_manager import StyleManager

        doc = Document()
        title_p = CLOPLOMatrixSubRenderer._ensure_matrix_title(doc)
        self.assertEqual(title_p.alignment, WD_ALIGN_PARAGRAPH.CENTER)

        legend_tbl = CLOPLOMatrixSubRenderer._ensure_matrix_legend(doc)
        self.assertEqual(legend_tbl.alignment, WD_TABLE_ALIGNMENT.CENTER)
        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        tblW = legend_tbl._tbl.tblPr.find(f"{{{w_ns}}}tblW")
        self.assertIsNotNone(tblW)
        self.assertEqual(tblW.attrib.get(f"{{{w_ns}}}w"), "5670")

        for row in legend_tbl.rows:
            for cell in row.cells:
                tcW = cell._tc.get_or_add_tcPr().find(f"{{{w_ns}}}tcW")
                self.assertIsNotNone(tcW)
                self.assertEqual(tcW.attrib.get(f"{{{w_ns}}}w"), "2835")

        p_style = {"alignment": "JUSTIFY"}
        StyleManager._format_paragraphs([title_p], p_style, {})
        p_jc = title_p._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc")
        self.assertIsNotNone(p_jc)
        self.assertEqual(p_jc.attrib.get(f"{{{w_ns}}}val"), "center")

    def test_preview_builder_serializes_centered_title_and_legend(self):
        from docx import Document
        from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
        from handlers.preview_builder import PreviewBuilder

        doc = Document()
        CLOPLOMatrixSubRenderer._ensure_matrix_title(doc)
        CLOPLOMatrixSubRenderer._ensure_matrix_legend(doc)

        elements = PreviewBuilder._serialize_body(doc._body._body)
        title_el = next((el for el in elements if el.get("type") == "paragraph" and "ma trận tích hợp" in "".join(r["text"] for r in el.get("runs", [])).lower()), None)
        self.assertIsNotNone(title_el)
        self.assertEqual(title_el.get("alignment"), "CENTER")

        legend_el = next((el for el in elements if el.get("type") == "table" and el.get("is_legend")), None)
        self.assertIsNotNone(legend_el)
        self.assertTrue(legend_el.get("borderless"))
        self.assertEqual(legend_el.get("alignment"), "CENTER")



class ScheduleMultiTableAlignmentTestCase(TestCase):
    def _create_mock_schedule_table(self, doc, num_sessions: int):
        total_rows = 4 + num_sessions + 1
        table = doc.add_table(rows=total_rows, cols=11)
        table.rows[3].cells[0].text = "(1)"
        for s in range(num_sessions):
            table.rows[4 + s].cells[0].text = str(s + 1)
            table.rows[4 + s].cells[2].text = "CLO1"
            table.rows[4 + s].cells[4].text = "10"
        table.rows[-1].cells[0].text = "Tổng cộng"
        table.rows[-1].cells[4].text = "100"
        return table
    def test_schedule_cell_alignments_shared_across_multiple_tables(self):
        from docx import Document
        from handlers.docx_renderer.style_manager import StyleManager

        doc = Document()
        table1 = self._create_mock_schedule_table(doc, num_sessions=1)
        table2 = self._create_mock_schedule_table(doc, num_sessions=3)

        block = TemplateBlock(code="teaching_sessions", name="Kế hoạch giảng dạy chi tiết", block_type="reference")
        block.config = {
            "code": "teaching_sessions",
            "cell_alignments": {
                "0,0": "CENTER",
                "3,2": "CENTER",
                "4,2": "CENTER",
                "-1,4": "RIGHT",
            },
        }

        StyleManager._format_tables([table1, table2], block, block_layout=None)

        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        for t in [table1, table2]:
            p00 = t.rows[0].cells[0].paragraphs[0]._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc")
            self.assertIsNotNone(p00)
            self.assertEqual(p00.attrib.get(f"{{{w_ns}}}val"), "center")

            p32 = t.rows[3].cells[2].paragraphs[0]._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc")
            self.assertIsNotNone(p32)
            self.assertEqual(p32.attrib.get(f"{{{w_ns}}}val"), "center")

            plast = t.rows[-1].cells[4].paragraphs[0]._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc")
            self.assertIsNotNone(plast)
            self.assertEqual(plast.attrib.get(f"{{{w_ns}}}val"), "right")

        for r_idx in [4, 5, 6]:
            p_data = table2.rows[r_idx].cells[2].paragraphs[0]._p.find(f"{{{w_ns}}}pPr/{{{w_ns}}}jc")
            self.assertIsNotNone(p_data)
            self.assertEqual(p_data.attrib.get(f"{{{w_ns}}}val"), "center")



class LecturerDisplayTypeTextTestCase(TestCase):
    def test_lecturer_info_display_type_table(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_008", name="Phụ trách môn học", block_type="reference")
        block.config = {"code": "lecturer_info", "display_type": "TABLE"}
        sub_map = {
            "lecturer_info": {
                "type": "reference",
                "code": "lecturer_info",
                "reference_data": {
                    "first_name": "Nam",
                    "last_name": "Nguyễn",
                    "email": "nam@ou.edu.vn",
                    "room": "P.101",
                    "faculty": "CNTT",
                },
            }
        }
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=sub_map)
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(len(doc.tables[0].rows), 4)

    def test_lecturer_info_display_type_text(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_008", name="Phụ trách môn học", block_type="reference")
        block.config = {"code": "lecturer_info", "display_type": "TEXT"}
        sub_map = {
            "lecturer_info": {
                "type": "reference",
                "code": "lecturer_info",
                "reference_data": {
                    "first_name": "Nam",
                    "last_name": "Nguyễn",
                    "email": "nam@ou.edu.vn",
                    "room": "P.101",
                    "faculty": "CNTT",
                },
            }
        }
        custom_cols = [
            {"column_label": "Học vị", "column_key": "custom_lecturer_info_001", "default_value": "Tiến sĩ"}
        ]
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=sub_map, custom_columns=custom_cols)
        self.assertEqual(len(doc.tables), 0)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertIn("Phụ trách môn học", paras[0])
        self.assertIn("• Khoa/Bộ môn: CNTT", paras[1])
        self.assertIn("• Giảng viên: Nguyễn Nam", paras[2])
        self.assertIn("• Email: nam@ou.edu.vn", paras[3])
        self.assertIn("• Phòng: P.101", paras[4])
        self.assertIn("• Học vị: Tiến sĩ", paras[5])



class CreditDisplayTypeStrategyTestCase(TestCase):
    def setUp(self):
        self.sub_map = {
            "credit": {
                "type": "reference",
                "code": "credit",
                "reference_data": {
                    "number_theory": 2,
                    "number_practice": 1,
                    "hour_self_study": 30,
                },
            }
        }
    def test_credit_display_type_table_keeps_table(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "display_type": "TABLE"}
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=self.sub_map)
        self.assertEqual(len(doc.tables), 1)

    def test_credit_display_type_text_inline(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "display_type": "TEXT", "text_format": "INLINE"}
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=self.sub_map)
        self.assertEqual(len(doc.tables), 0)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertIn("Số tín chỉ", paras[0])
        self.assertIn("Tổng số: 3 tín chỉ (Lý thuyết: 2, Thực hành: 1, Số giờ tự học: 30 giờ)", paras[1])

    def test_credit_display_type_text_inline_with_custom_columns(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "display_type": "TEXT", "text_format": "INLINE"}
        custom_cols = [
            {"column_label": "Ghi chú", "column_key": "custom_credit_001", "default_value": "Môn bắt buộc"}
        ]
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=self.sub_map, custom_columns=custom_cols)
        self.assertEqual(len(doc.tables), 0)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertIn("Ghi chú: Môn bắt buộc", paras[1])

    def test_credit_display_type_text_bullet(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "display_type": "TEXT", "text_format": "BULLET"}
        custom_cols = [
            {"column_label": "Ghi chú", "column_key": "custom_credit_001", "default_value": "Môn tự chọn"}
        ]
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=self.sub_map, custom_columns=custom_cols)
        self.assertEqual(len(doc.tables), 0)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertIn("Số tín chỉ", paras[0])
        self.assertIn("• Tổng số: 3 tín chỉ", paras[1])
        self.assertIn("• Lý thuyết: 2 tín chỉ", paras[2])
        self.assertIn("• Thực hành: 1 tín chỉ", paras[3])
        self.assertIn("• Số giờ tự học: 30 giờ", paras[4])
        self.assertIn("• Ghi chú: Môn tự chọn", paras[5])

    def test_credit_text_with_label_overrides(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "display_type": "TEXT", "text_format": "INLINE"}
        block_layout = {
            "label_overrides": {
                "credit": {
                    "credit_total": "Tổng tín chỉ",
                    "number_theory": "Lý thuyết chuẩn",
                }
            }
        }
        BlockProcessor._render_block(doc, block, {}, block_layout, sub_sections_map=self.sub_map)
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertIn("Tổng tín chỉ: 3 tín chỉ (Lý thuyết chuẩn: 2, Thực hành: 1, Số giờ tự học: 30 giờ)", paras[1])

    def test_credit_hybrid_with_three_text_custom_columns(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor
        from handlers.preview_builder import PreviewBuilder

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "table_code": "credit", "display_type": "TABLE"}
        block_layout = {"named_styles": {"SYLLABUS_TABLE_BODY": {"bold": False}}}
        custom_cols = [
            {"column_key": "c_1", "column_label": "Hình thức", "column_type": "text", "default_value": "Bắt buộc"},
            {"column_key": "c_2", "column_label": "Ngôn ngữ", "column_type": "text", "default_value": "Tiếng Việt"},
            {"column_key": "c_3", "column_label": "Ghi chú", "column_type": "text", "default_value": "Có thực hành"},
        ]
        BlockProcessor._render_block(
            doc, block, {}, block_layout, sub_sections_map=self.sub_map, custom_columns=custom_cols
        )
        self.assertEqual(len(doc.tables), 1)
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.columns), 4)
        self.assertEqual(len(tbl.rows), 4)
        self.assertEqual(tbl.rows[2].cells[0].text, "Hình thức: Bắt buộc")
        self.assertEqual(tbl.rows[2].cells[2].text, "Ngôn ngữ: Tiếng Việt")
        self.assertEqual(tbl.rows[3].cells[0].text, "Ghi chú: Có thực hành")
        self.assertTrue(tbl.rows[2].cells[0].paragraphs[0].runs[0].bold)
        self.assertFalse(tbl.rows[2].cells[0].paragraphs[0].runs[1].bold)

        serialized = PreviewBuilder._serialize_table(tbl._tbl)
        self.assertEqual(len(serialized["rows"][0]["cells"]), 4)
        self.assertEqual([c["colspan"] for c in serialized["rows"][2]["cells"]], [2, 2])
        self.assertEqual([c["colspan"] for c in serialized["rows"][3]["cells"]], [4])

    def test_credit_hybrid_keeps_numeric_cols_horizontal_and_text_cols_below(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor
        from handlers.preview_builder import PreviewBuilder

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "table_code": "credit", "display_type": "TABLE"}
        custom_cols = [
            {"column_key": "c_num", "column_label": "Số buổi", "column_type": "int", "default_value": "15"},
            {"column_key": "c_txt1", "column_label": "Hình thức", "column_type": "text", "default_value": "Bắt buộc"},
            {"column_key": "c_txt2", "column_label": "Ghi chú", "column_type": "text", "default_value": "Phòng máy"},
        ]
        BlockProcessor._render_block(
            doc, block, {}, {}, sub_sections_map=self.sub_map, custom_columns=custom_cols
        )
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.columns), 5)
        self.assertEqual(len(tbl.rows), 3)
        self.assertEqual(tbl.rows[0].cells[4].text, "Số buổi")
        self.assertEqual(tbl.rows[1].cells[4].text, "15")
        serialized = PreviewBuilder._serialize_table(tbl._tbl)
        self.assertEqual([c["colspan"] for c in serialized["rows"][2]["cells"]], [2, 3])

    def test_credit_two_numeric_custom_columns_stay_horizontal(self):
        from docx import Document
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        block = TemplateBlock(code="BLOCK_CREDIT", name="Số tín chỉ", block_type="reference")
        block.config = {"code": "credit", "table_code": "credit", "display_type": "TABLE"}
        custom_cols = [
            {"column_key": "c_1", "column_label": "Số buổi", "column_type": "int", "default_value": "15"},
            {"column_key": "c_2", "column_label": "Số tuần", "column_type": "decimal", "default_value": "7.5"},
        ]
        BlockProcessor._render_block(
            doc, block, {}, {}, sub_sections_map=self.sub_map, custom_columns=custom_cols
        )
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.columns), 6)
        self.assertEqual(len(tbl.rows), 2)



class TableManagerLabelOverridesTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_superuser(
            username="test_lo_admin",
            email="lo_admin@test.com",
            password="test_password"
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Label Overrides Test",
            version="v1.0",
            block_layout={
                "label_overrides": {
                    "credit": {
                        "number_theory": "Lý thuyết (Chuẩn)",
                    }
                }
            }
        )
        self.credit_block = TemplateBlock.objects.create(
            template=self.template,
            code="credit_block",
            name="Số tín chỉ",
            block_type="reference",
            config={"code": "credit", "table_code": "credit"},
            position=1,
        )
    def test_apply_grid_label_overrides(self):
        from docx import Document
        from handlers.docx_renderer.table_manager import TableManager

        doc = Document()
        table = doc.add_table(rows=2, cols=4)
        headers = ["Tổng số/Total", "Lý thuyết/Theory", "Thực hành/Practice", "Số giờ tự học/Self-study"]
        for idx, h in enumerate(headers):
            table.rows[0].cells[idx].text = h

        label_overrides = {
            "credit": {
                "number_theory": "Lý thuyết (Tiết chuẩn)",
                "hour_self_study": "Thời gian tự nghiên cứu",
            }
        }
        TableManager._apply_label_overrides_to_table(table, "credit", label_overrides)
        self.assertEqual(table.rows[0].cells[1].text, "Lý thuyết (Tiết chuẩn)")
        self.assertEqual(table.rows[0].cells[3].text, "Thời gian tự nghiên cứu")
        self.assertEqual(table.rows[0].cells[0].text, "Tổng số/Total")

    def test_apply_kv_label_overrides(self):
        from docx import Document
        from handlers.docx_renderer.table_manager import TableManager

        doc = Document()
        table = doc.add_table(rows=0, cols=2)
        rows_data = [
            ("Khoa/Bộ môn", "Khoa CNTT"),
            ("Giảng viên", "TS. Nguyễn Nam"),
            ("Email", "nam@ou.edu.vn"),
            ("Phòng", "P.501"),
        ]
        for lbl, val in rows_data:
            r = table.add_row()
            r.cells[0].text = lbl
            r.cells[1].text = val

        label_overrides = {
            "lecturer_info": {
                "faculty": "Đơn vị đào tạo",
                "email": "Hòm thư điện tử",
            }
        }
        TableManager._apply_label_overrides_to_table(table, "lecturer_info", label_overrides)
        self.assertEqual(table.rows[0].cells[0].text, "Đơn vị đào tạo")
        self.assertEqual(table.rows[1].cells[0].text, "Giảng viên")
        self.assertEqual(table.rows[2].cells[0].text, "Hòm thư điện tử")

    def test_batch_save_with_label_overrides(self):
        self.client.force_authenticate(user=self.admin_user)
        url = f"/templates/{self.template.id}/blocks/{self.credit_block.id}/batch-save/"
        payload = {
            "style_config": {"title_style": {"bold": True}},
            "config": {"code": "credit", "table_code": "credit"},
            "label_overrides": {
                "number_theory": "Lý thuyết (Tiết chuẩn)",
                "number_practice": "Thực hành (Tiết chuẩn)",
            },
        }
        res = self.client.post(url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.template.refresh_from_db()
        lo = self.template.block_layout.get("label_overrides", {}).get("credit", {})
        self.assertEqual(lo.get("number_theory"), "Lý thuyết (Tiết chuẩn)")
        self.assertEqual(lo.get("number_practice"), "Thực hành (Tiết chuẩn)")
        self.assertIn("block_layout", res.data)

    def test_syllabus_detail_serializer_label_overrides(self):
        from syllabuses.models import Syllabus, Subject, Credit, Faculty, Lecturer
        from syllabuses.serializer import SyllabusDetailSerializer

        faculty = Faculty.objects.create(name="Khoa CNTT Test")
        lecturer = Lecturer.objects.create(user=self.admin_user, faculty=faculty)
        credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        subject = Subject.objects.create(name="CS101", code="CS101", credit=credit)
        syllabus = Syllabus.objects.create(
            name="Syllabus CS101",
            subject=subject,
            faculty=faculty,
            lecturer=lecturer,
            template=self.template,
        )
        serializer = SyllabusDetailSerializer(syllabus)
        self.assertIn("label_overrides", serializer.data)
        self.assertEqual(
            serializer.data["label_overrides"].get("credit", {}).get("number_theory"),
            "Lý thuyết (Chuẩn)",
        )

    def test_template_clone_full_data_preservation(self):
        from syllabuses.models import CustomColumn, TemplateMainSection, TemplateTextSubSection
        from services.template.template_block_sync_service import TemplateBlockSyncService

        col = CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_001",
            column_label="Ghi chú test",
            column_type="text",
            is_active=True,
        )
        main_sec = TemplateMainSection.objects.create(
            template=self.template,
            name="Phần 1",
            code="SECTION_1",
            position=1,
        )
        sub_sec = TemplateTextSubSection.objects.create(
            main_section=main_sec,
            name="Mô tả",
            code="TEXT_01",
            type="text",
            position=1,
            display_mode="input",
        )
        TemplateBlockSyncService.sync_blocks_for_template(self.template)

        self.client.force_authenticate(user=self.admin_user)
        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            {"new_name": "Cloned Test Template", "new_version": "v9.9"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)

        cloned_tpl = TemplateSyllabus.objects.get(id=res.data["id"])
        self.assertEqual(cloned_tpl.parent_id, self.template.id)
        self.assertEqual(
            cloned_tpl.custom_columns.filter(is_active=True).count(),
            self.template.custom_columns.filter(is_active=True).count(),
        )
        self.assertEqual(
            cloned_tpl.blocks.filter(is_active=True).count(),
            self.template.blocks.filter(is_active=True).count(),
        )
        self.assertEqual(cloned_tpl.block_layout, self.template.block_layout)


class MaterialSubRendererIsolationTestCase(TestCase):

    def test_material_renderer_scoped_to_current_block_in_full_doc(self):
        from handlers.docx_renderer.block_processor import BlockProcessor

        doc = Document()
        credit_p = doc.add_paragraph("• Tổng số: Giáo trình Cấu trúc dữ liệu hỗ trợ thực hành.")
        other_p = doc.add_paragraph("10. Mục kế tiếp cần giữ nguyên")

        block = TemplateBlock(
            code="learning_material",
            name="Học liệu",
            block_type="reference",
            config={"code": "learning_material"},
        )
        sub_map = {
            "learning_material": {
                "type": "reference",
                "code": "learning_material",
                "reference_data": [
                    {"name": "Giáo trình Python", "type_material": {"name": "Giáo trình"}},
                    {"name": "Tài liệu tham khảo SQL", "type_material": {"name": "Tài liệu tham khảo"}},
                ],
            }
        }
        BlockProcessor._render_block(doc, block, {}, {}, sub_sections_map=sub_map, sub_position=5)

        self.assertIn("Giáo trình Cấu trúc dữ liệu", credit_p.text)
        self.assertEqual(other_p.text, "10. Mục kế tiếp cần giữ nguyên")
        texts = [p.text for p in doc.paragraphs]
        idx = texts.index("5. Học liệu")
        self.assertEqual(
            texts[idx:idx + 5],
            [
                "5. Học liệu",
                "• Giáo trình / Textbooks:",
                "[1]. Giáo trình Python",
                "• Tài liệu tham khảo / Other Materials:",
                "[2]. Tài liệu tham khảo SQL",
            ],
        )

    def test_schedule_renderer_maps_material_indices_matching_material_section(self):
        from handlers.renderers.complex.material_renderer import MaterialSubRenderer
        from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer

        doc = Document()
        ctx = {}
        materials_sub = {
            "code": "learning_material",
            "reference_data": [
                {"id": 10, "name": "Giáo trình CTDL", "type_material": {"name": "Giáo trình"}},
                {"id": 25, "name": "CLRS 4th", "type_material": {"name": "Tài liệu tham khảo"}},
                {"id": 31, "name": "Sedgewick", "type_material": {"name": "Tài liệu tham khảo"}},
            ],
        }
        MaterialSubRenderer().render(doc, materials_sub, ctx)

        sched_sub = {
            "code": "teaching_sessions",
            "reference_data": [
                {
                    "schedule_group": {"name": "Sáng"},
                    "teaching_sessions": [
                        {
                            "session_no": 1,
                            "content": "Chương 1",
                            "learning_materials": [
                                {"id": 31, "name": "Sedgewick"},
                                {"id": 25, "name": "CLRS 4th"},
                            ],
                        }
                    ],
                }
            ],
        }
        ScheduleSubRenderer().render(doc, sched_sub, ctx)
        tbl = doc.tables[-1]
        data_row = tbl.rows[4]
        self.assertEqual(data_row.cells[-1].text, "[3][2]")

    def test_schedule_supports_many_groups_with_unique_group_id_keys(self):
        from docx import Document
        from handlers.docx_renderer.table_manager import TableManager
        from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer

        tpl = TemplateSyllabus.objects.create(name="Multi Group Tpl", version="1.0")
        col = CustomColumn.objects.create(
            template=tpl,
            table_code="teaching_sessions",
            column_key="custom_teaching_sessions_001",
            column_label="Phòng học",
            column_type="text",
            default_value="-",
        )
        for gid in range(101, 106):
            CustomColumnValue.objects.create(
                column=col,
                object_id=f"g{gid}_1",
                value=f"P.{gid}",
            )

        ref_data = [
            {
                "schedule_group": {"id": gid, "name": f"Nhóm lớp {gid}"},
                "teaching_sessions": [{"session_no": 1, "content": f"Bài {gid}"}],
            }
            for gid in range(101, 106)
        ]
        doc = Document()
        ScheduleSubRenderer().render(
            doc, {"type": "reference", "code": "teaching_sessions", "reference_data": ref_data}, {}
        )
        self.assertEqual(len(doc.tables), 5)

        fake_block = type("Blk", (), {"template_id": tpl.id, "config": {}})()
        TableManager._apply_custom_columns(
            list(doc.tables),
            [{"column_key": col.column_key, "column_label": col.column_label, "default_value": "-"}],
            fake_block,
            syllabus=object(),
            object_ids=None,
            target_table_index=0,
            table_code="teaching_sessions",
        )
        rendered_rooms = [tbl.rows[4].cells[-1].text for tbl in doc.tables]
        self.assertEqual(rendered_rooms, ["P.101", "P.102", "P.103", "P.104", "P.105"])




