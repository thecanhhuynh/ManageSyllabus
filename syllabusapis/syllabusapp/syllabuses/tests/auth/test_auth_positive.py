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
    """Bộ kiểm thử cho chức năng Đăng ký người dùng và tạo Lecturer đi kèm."""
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
    def test_register_success_creates_user_and_lecturer(self):
        """Kiểm tra đăng ký thành công: Tạo đồng thời User và Lecturer, password bị ẩn."""
        response = self.client.post(
            self.register_url, self.valid_payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "nguyenvana")
        self.assertEqual(response.data["email"], "nguyenvana@example.com")
        self.assertNotIn("password", response.data)

        user = User.objects.filter(username="nguyenvana").first()
        self.assertIsNotNone(user)
        self.assertTrue(user.check_password("SecurePassword123@"))
        self.assertEqual(user.user_role, User.UserRole.USER)

        lecturer = Lecturer.objects.filter(user=user).first()
        self.assertIsNotNone(lecturer)
        self.assertEqual(lecturer.user, user)



class AdminUserManagementTestCase(TestCase):
    """Bộ kiểm thử cho chức năng Quản lý người dùng dành cho Admin."""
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
    def test_admin_can_list_users(self):
        """Admin có thể lấy danh sách người dùng thành công (HTTP 200 OK)."""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertGreaterEqual(len(response.data["results"]), 3)

    def test_admin_can_filter_by_role_and_search(self):
        """Admin có thể lọc người dùng theo role và tìm kiếm theo từ khóa."""
        self.client.force_authenticate(user=self.admin_user)

        res_filter = self.client.get("/admin/users/?user_role=specialist")
        self.assertEqual(res_filter.status_code, status.HTTP_200_OK)
        results = res_filter.data["results"]
        self.assertTrue(all(u["user_role"] == "specialist" for u in results))

        res_search = self.client.get("/admin/users/?q=regular_user")
        self.assertEqual(res_search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_search.data["results"]), 1)
        self.assertEqual(res_search.data["results"][0]["username"], "regular_user")

    def test_admin_can_retrieve_user_detail(self):
        """Admin có thể xem chi tiết user kèm thông tin Lecturer."""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(f"/admin/users/{self.regular_user.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "regular_user")
        self.assertIn("lecturer", response.data)
        self.assertEqual(response.data["lecturer"]["room"], "Room A1")

    def test_admin_can_update_user_and_lecturer(self):
        """Admin có thể cập nhật thông tin User và Lecturer liên quan."""
        self.client.force_authenticate(user=self.admin_user)
        payload = {
            "first_name": "Nguyen",
            "last_name": "Van B",
            "room": "Room C303",
        }
        response = self.client.patch(
            f"/admin/users/{self.regular_user.id}/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.regular_user.refresh_from_db()
        self.assertEqual(self.regular_user.first_name, "Nguyen")
        self.assertEqual(self.regular_user.lecturer_profile.room, "Room C303")

    def test_admin_can_soft_delete_user(self):
        """Admin có thể vô hiệu hóa (soft delete) user, không xóa vật lý khỏi database."""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.delete(f"/admin/users/{self.regular_user.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.regular_user.refresh_from_db()
        self.assertFalse(self.regular_user.is_active)
        self.assertFalse(self.regular_user.active)
        self.assertTrue(User.objects.filter(id=self.regular_user.id).exists())

    def test_admin_can_activate_user(self):
        """Admin có thể kích hoạt lại tài khoản đã bị vô hiệu hóa."""
        self.regular_user.is_active = False
        self.regular_user.active = False
        self.regular_user.save()

        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(f"/admin/users/{self.regular_user.id}/activate/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.regular_user.refresh_from_db()
        self.assertTrue(self.regular_user.is_active)
        self.assertTrue(self.regular_user.active)

    def test_authenticated_can_read_catalog_endpoints(self):
        self.client.force_authenticate(user=self.regular_user)
        for url in [
            "/type-requirements/",
            "/learning-materials/",
            "/type-learning-materials/",
            "/schedule-groups/",
            "/training-programs/",
        ]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_200_OK, msg=url)

    def test_admin_can_create_training_program(self):
        from syllabuses.models import Major
        from syllabuses.serializer import MajorSerializer

        major = Major.objects.create(name="Khoa hoc may tinh", code="CS01", faculty=self.faculty)
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            "/training-programs/",
            {
                "name": "CTDT KTPM",
                "academic_year": 2026,
                "major": MajorSerializer(major).data,
                "inherit_from_id": None,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    async def test_sse_accepts_valid_query_token(self):
        from asgiref.sync import sync_to_async
        from django.test import AsyncClient
        from oauth2_provider.models import AccessToken, get_application_model
        from services.realtime.sse_broker import sse_broker

        def _create_token():
            Application = get_application_model()
            app = Application.objects.create(
                name="TestSseApp",
                client_type=Application.CLIENT_CONFIDENTIAL,
                authorization_grant_type=Application.GRANT_PASSWORD,
            )
            AccessToken.objects.create(
                user=self.regular_user,
                application=app,
                token="valid_sse_tok_123",
                expires=timezone.now() + timedelta(hours=1),
                scope="read write",
            )

        await sync_to_async(_create_token)()

        async def _fake_ensure(self_broker, new_channels):
            return None

        await sse_broker.reset()
        with patch.object(
            type(sse_broker), "_ensure_pubsub_subscribed", _fake_ensure
        ):
            async_client = AsyncClient()
            response = await async_client.get(
                "/sse/sync-stream/?token=valid_sse_tok_123"
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn("text/event-stream", response["Content-Type"])

            stream = aiter(response.streaming_content)
            first_chunk = await anext(stream)
            self.assertIn(b": connected", first_chunk)

            sse_broker.dispatch_message(
                "syllabus_sync_channel",
                '{"event_id":"evt-1","action":"sync_completed"}',
            )
            event_chunk = await anext(stream)
            self.assertIn(b"id: evt-1", event_chunk)
            self.assertIn(b"sync_completed", event_chunk)
            await stream.aclose()
            response.close()
        await sse_broker.reset()


