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


class DigitalSignatureTestCase(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Công nghệ Thông tin")
        self.user_gv = User.objects.create_user(
            username="gv_test", password="password", first_name="Thành", last_name="Dương Hữu"
        )
        self.lecturer_gv = Lecturer.objects.create(
            user=self.user_gv, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.LECTURER
        )
        self.user_dean = User.objects.create_user(
            username="dean_test", password="password", first_name="Vinh", last_name="Trương Hoàng"
        )
        self.lecturer_dean = Lecturer.objects.create(
            user=self.user_dean, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.VICE_DEAN
        )
        self.credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=90)
        self.subject = Subject.objects.create(code="IT101", name="Nhập môn lập trình", credit=self.credit)
        self.template = TemplateSyllabus.objects.create(name="Template CNTT", version="v1.0")
        self.syllabus = Syllabus.objects.create(
            name="Đề cương NMLT", subject=self.subject, faculty=self.faculty,
            lecturer=self.lecturer_gv, template=self.template, status="draft"
        )
    def _make_complete_syllabus(self, syllabus):
        ta, _ = TypeAssessment.objects.get_or_create(name="Đánh giá quá trình")
        ass = Assessment.objects.create(syllabus=syllabus, type_assessment=ta)
        Method.objects.create(assessment=ass, weight=100, name="Kiểm tra cuối kỳ")
        sg, _ = ScheduleGroup.objects.get_or_create(name="Nhóm 1")
        TeachingSession.objects.create(syllabus=syllabus, schedule_group=sg, session_no=1, content="Bài 1")
        co = CourseObjective.objects.create(syllabus=syllabus, content="Mục tiêu 1", position=1)
        CourseLearningOutcome.objects.create(course_objective=co, content="Chuẩn đầu ra 1", position=1)
        lm, _ = LearningMaterial.objects.get_or_create(name="Tài liệu tham khảo 1")
        tm, _ = TypeLearningMaterial.objects.get_or_create(name="Giáo trình chính")
        SyllabusLearningMaterial.objects.create(syllabus=syllabus, learning_material=lm, type_material=tm)
    def test_assessment_negative_weight_validation(self):
        from syllabuses.serializer import SyllabusDetailSerializer
        from rest_framework.exceptions import ValidationError

        serializer = SyllabusDetailSerializer()
        invalid_ref_data = [
            {
                "type_assessment": {"id": 1},
                "assessment_methods": [
                    {"name": "A", "weight": -10},
                    {"name": "B", "weight": 110}
                ]
            }
        ]
        with self.assertRaises(ValidationError) as ctx:
            serializer._update_assessment(self.syllabus, invalid_ref_data)
        self.assertIn("từ 0% đến 100%", str(ctx.exception))

    def test_teaching_schedule_duplicate_sessions(self):
        from syllabuses.serializer import SyllabusDetailSerializer
        from rest_framework.exceptions import ValidationError

        serializer = SyllabusDetailSerializer()
        invalid_sessions = [
            {
                "schedule_group": {"id": 1},
                "teaching_sessions": [
                    {"session_no": 1, "content": "B1"},
                    {"session_no": 1, "content": "B1 trùng"}
                ]
            }
        ]
        with self.assertRaises(ValidationError) as ctx:
            serializer._update_teaching_schedule(self.syllabus, invalid_sessions)
        self.assertIn("bị trùng lặp", str(ctx.exception))

    def test_duplicate_subject_in_training_program(self):
        from syllabuses.serializer import SyllabusSerializer
        from syllabuses.models import Major, TrainingProgram

        major, _ = Major.objects.get_or_create(
            code="CNTT",
            defaults={"name": "Công nghệ thông tin", "faculty": self.faculty}
        )
        tp, _ = TrainingProgram.objects.get_or_create(
            name="CTĐT CNTT 2026",
            academic_year=2026,
            defaults={"major": major}
        )
        self.syllabus.training_programs.add(tp)

        serializer = SyllabusSerializer(data={
            "name": "Đề cương trùng môn",
            "subject_obj": self.subject.id,
            "training_program_obj": tp.id,
            "template_obj": self.template.id,
            "faculty_obj": self.faculty.id,
            "lecturer_obj": self.lecturer_gv.user.id
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("đã có đề cương", str(serializer.errors))

    def test_teaching_session_empty_content_rejected(self):
        from syllabuses.serializer import SyllabusDetailSerializer
        from syllabuses.models import ScheduleGroup
        from rest_framework.exceptions import ValidationError

        sg, _ = ScheduleGroup.objects.get_or_create(name="Lý thuyết")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)

        invalid_data = [{
            "schedule_group": {"id": sg.id},
            "teaching_sessions": [{
                "session_no": 1,
                "content": "   ",
                "session_activities": []
            }]
        }]
        with self.assertRaises(ValidationError) as ctx:
            serializer._update_teaching_schedule(self.syllabus, invalid_data)
        self.assertIn("không được để trống", str(ctx.exception))


