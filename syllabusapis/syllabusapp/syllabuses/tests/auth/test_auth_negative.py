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


class UserRegistrationTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = "/api/auth/register/"
        self.valid_payload = {
            "username": "nguyenvana",
            "password": "SecurePassword123@",
            "email": "nguyenvana@example.com",
            "first_name": "Van A",
            "last_name": "Nguyen",
        }
    def test_register_duplicate_username_returns_409(self):
        self.client.post(self.register_url, self.valid_payload, format="json")

        duplicate_payload = self.valid_payload.copy()
        duplicate_payload["email"] = "other_email@example.com"
        response = self.client.post(
            self.register_url, duplicate_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("error", response.data)

    def test_register_duplicate_email_returns_409(self):
        self.client.post(self.register_url, self.valid_payload, format="json")

        duplicate_payload = self.valid_payload.copy()
        duplicate_payload["username"] = "other_username"
        response = self.client.post(
            self.register_url, duplicate_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("error", response.data)

    def test_register_missing_username_returns_400(self):
        invalid_payload = self.valid_payload.copy()
        invalid_payload["username"] = ""

        response = self.client.post(
            self.register_url, invalid_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    @patch("syllabuses.models.Lecturer.objects.create")
    def test_register_lecturer_failure_rollbacks_user(self, mock_create_lecturer):
        mock_create_lecturer.side_effect = DatabaseError("Mô phỏng lỗi DB khi tạo Lecturer")

        fail_payload = {
            "username": "user_will_be_rollbacked",
            "password": "Password123@",
            "email": "rollback@example.com",
            "first_name": "Test",
            "last_name": "Rollback",
        }

        response = self.client.post(
            self.register_url, fail_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        user_exists = User.objects.filter(username="user_will_be_rollbacked").exists()
        self.assertFalse(
            user_exists,
            "User vẫn tồn tại trong database! Rollback thất bại khi tạo Lecturer gặp lỗi.",
        )



class AdminUserManagementTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="admin_user",
            password="AdminPassword123@",
            email="admin@example.com",
            user_role=User.UserRole.ADMIN,
        )
        self.regular_user = User.objects.create_user(
            username="regular_user",
            password="UserPassword123@",
            email="regular@example.com",
            user_role=User.UserRole.USER,
        )
        Lecturer.objects.create(user=self.regular_user, room="Room A1")

        self.specialist_user = User.objects.create_user(
            username="specialist_user",
            password="SpecialistPassword123@",
            email="specialist@example.com",
            user_role=User.UserRole.SPECIALIST,
        )
        Lecturer.objects.create(user=self.specialist_user, room="Room B2")
        self.faculty = Faculty.objects.create(name="Khoa Cong nghe Thong tin")
    def test_non_admin_cannot_access_admin_users(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get("/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_user_cannot_access_admin_users(self):
        response = self.client.get("/admin/users/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_admin_cannot_self_deactivate(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.delete(f"/admin/users/{self.admin_user.id}/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_active)

    def test_admin_can_update_user_faculty_and_empty_room(self):
        self.client.force_authenticate(user=self.admin_user)
        payload = {
            "faculty": self.faculty.id,
            "room": "",
        }
        response = self.client.patch(
            f"/admin/users/{self.regular_user.id}/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.regular_user.refresh_from_db()
        self.assertEqual(self.regular_user.lecturer_profile.faculty, self.faculty)
        self.assertEqual(self.regular_user.lecturer_profile.room, "")

        clear_payload = {"faculty": None}
        res_clear = self.client.patch(
            f"/admin/users/{self.regular_user.id}/", clear_payload, format="json"
        )
        self.assertEqual(res_clear.status_code, status.HTTP_200_OK)
        self.regular_user.refresh_from_db()
        self.assertIsNone(self.regular_user.lecturer_profile.faculty)

    def test_unauthenticated_cannot_access_catalog_or_sse(self):
        for url in [
            "/type-requirements/",
            "/learning-materials/",
            "/type-learning-materials/",
            "/schedule-groups/",
            "/training-programs/",
        ]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED, msg=url)

        sse_res = self.client.get("/sse/sync-stream/")
        self.assertEqual(sse_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_sse_rejects_invalid_or_expired_token(self):
        from oauth2_provider.models import AccessToken, get_application_model

        bad_res = self.client.get("/sse/sync-stream/?token=invalid_token_xyz")
        self.assertEqual(bad_res.status_code, status.HTTP_401_UNAUTHORIZED)

        Application = get_application_model()
        app = Application.objects.create(
            name="TestApp",
            client_type=Application.CLIENT_CONFIDENTIAL,
            authorization_grant_type=Application.GRANT_PASSWORD,
        )
        AccessToken.objects.create(
            user=self.regular_user,
            application=app,
            token="expired_tok_123",
            expires=timezone.now() - timedelta(minutes=5),
            scope="read write",
        )
        exp_res = self.client.get("/sse/sync-stream/?token=expired_tok_123")
        self.assertEqual(exp_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_admin_cannot_modify_training_programs(self):
        from syllabuses.models import Major, TrainingProgram

        major = Major.objects.create(name="Cong nghe phan mem", code="SE01", faculty=self.faculty)
        program = TrainingProgram.objects.create(name="CTDT 2026", academic_year=2026, major=major)

        for actor in [self.regular_user, self.specialist_user]:
            self.client.force_authenticate(user=actor)
            res_post = self.client.post(
                "/training-programs/",
                {"name": "CTDT 2027", "academic_year": 2027, "major": {"id": major.id}},
                format="json",
            )
            self.assertEqual(res_post.status_code, status.HTTP_403_FORBIDDEN)

            res_patch = self.client.patch(
                f"/training-programs/{program.id}/",
                {"name": "Updated"},
                format="json",
            )
            self.assertEqual(res_patch.status_code, status.HTTP_403_FORBIDDEN)

            res_del = self.client.delete(f"/training-programs/{program.id}/")
            self.assertEqual(res_del.status_code, status.HTTP_403_FORBIDDEN)


