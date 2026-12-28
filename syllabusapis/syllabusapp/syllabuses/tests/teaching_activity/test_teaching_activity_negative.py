from django.test import TestCase
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    ScheduleGroup,
    Subject,
    Syllabus,
    TeachingSession,
    TemplateBlock,
    TemplateSyllabus,
    User,
)
from syllabuses.serializer import SyllabusDetailSerializer


class TestTeachingActivityNegative(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="testuser_neg", password="password")
        self.lecturer = Lecturer.objects.create(user=self.user)
        self.faculty = Faculty.objects.create(name="CNTT_NEG")
        self.credit = Credit.objects.create(
            number_theory=2, number_practice=1, hour_self_study=60
        )
        self.subject = Subject.objects.create(
            code="IT002_NEG",
            name="Lập trình hướng đối tượng",
            credit=self.credit,
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Test NEG", version="v1.0"
        )
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Test NEG",
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=self.template,
        )
        self.schedule_group = ScheduleGroup.objects.create(name="Lý thuyết")

    def test_serializer_ignores_blank_activity_name(self):
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        payload = [
            {
                "schedule_group": {"id": self.schedule_group.id},
                "teaching_sessions": [
                    {
                        "session_no": 1,
                        "content": "Buổi kiểm tra tên rỗng",
                        "session_activities": [
                            {"name": "   ", "content": "Bỏ qua", "hours": 2.0},
                            {"name": "Thực hành", "content": "Hợp lệ", "hours": -5},
                        ],
                    }
                ],
            }
        ]
        serializer._update_teaching_schedule(self.syllabus, payload)
        session = TeachingSession.objects.get(syllabus=self.syllabus, session_no=1)
        self.assertEqual(session.session_activities.count(), 1)
        act = session.session_activities.first()
        self.assertEqual(act.name, "Thực hành")
        self.assertEqual(act.hours, 0.0)

    def test_schedule_sub_renderer_empty_activities_does_not_crash(self):
        item_data = {"session_no": 1, "content": "Rỗng", "session_activities": []}
        act, hrs = ScheduleSubRenderer._extract_activity_data(item_data, "offline")
        self.assertEqual(act, "")
        self.assertEqual(hrs, 0.0)

    def test_duplicate_session_within_same_schedule_group_raises_error_with_group_name(self):
        evening_group = ScheduleGroup.objects.create(name="Lớp buổi tối")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        payload = [
            {
                "schedule_group": {"id": self.schedule_group.id, "name": "Lý thuyết"},
                "teaching_sessions": [
                    {"session_no": 1, "content": "Buổi 1 hợp lệ"},
                ],
            },
            {
                "schedule_group": {"id": evening_group.id, "name": "Lớp buổi tối"},
                "teaching_sessions": [
                    {"session_no": 1, "content": "Tối B1"},
                    {"session_no": 1, "content": "Tối B1 bị trùng"},
                ],
            },
        ]
        with self.assertRaises(ValidationError) as ctx:
            serializer._update_teaching_schedule(self.syllabus, payload)
        err_str = str(ctx.exception)
        self.assertIn("Lớp buổi tối", err_str)
        self.assertIn("Buổi 1", err_str)

    def test_batch_save_empty_activity_types_returns_400(self):
        admin_user = User.objects.create_superuser(
            username="admin_act_neg", password="password", email="admin_neg@ou.edu.vn"
        )
        self.client.force_authenticate(user=admin_user)
        block = TemplateBlock.objects.create(
            template=self.template,
            code="teaching_sessions",
            name="Kế hoạch giảng dạy",
            block_type="reference",
            config={"code": "teaching_sessions", "table_code": "teaching_sessions"},
        )
        res = self.client.post(
            f"/blocks/{block.id}/batch-save/",
            {
                "config": {
                    "code": "teaching_sessions",
                    "table_code": "teaching_sessions",
                    "activity_types": [],
                }
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("tối thiểu 1 hoạt động", str(res.data))
