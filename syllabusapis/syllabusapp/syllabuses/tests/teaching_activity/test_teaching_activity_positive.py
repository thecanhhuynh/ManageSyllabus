from django.test import TestCase
from docx import Document
from rest_framework import status
from rest_framework.test import APIClient

from handlers.data_mapper import _extract_schedule_sub
from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    ScheduleGroup,
    Subject,
    Syllabus,
    TeachingSession,
    TeachingSessionActivity,
    TemplateBlock,
    TemplateSyllabus,
    User,
)
from syllabuses.serializer import SyllabusDetailSerializer, TeachingSessionSerializer


class TestTeachingActivityPositive(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="testuser_pos", password="password")
        self.lecturer = Lecturer.objects.create(user=self.user)
        self.faculty = Faculty.objects.create(name="CNTT_POS")
        self.credit = Credit.objects.create(
            number_theory=3, number_practice=0, hour_self_study=90
        )
        self.subject = Subject.objects.create(
            code="IT001_POS",
            name="Nhập môn lập trình",
            credit=self.credit,
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Test POS", version="v1.0"
        )
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Test POS",
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=self.template,
        )
        self.schedule_group = ScheduleGroup.objects.create(name="Lớp buổi sáng")

    def test_session_activity_creation_and_serialization(self):
        session = TeachingSession.objects.create(
            syllabus=self.syllabus,
            schedule_group=self.schedule_group,
            session_no=1,
            content="Chương 1: Giới thiệu Python",
        )
        TeachingSessionActivity.objects.create(
            teaching_session=session,
            name="Hoạt động trên lớp (Offline)",
            content="Nghe giảng và thảo luận",
            hours=3.0,
            position=0,
        )
        TeachingSessionActivity.objects.create(
            teaching_session=session,
            name="Hoạt động trực tuyến (Online)",
            content="Xem video bài giảng",
            hours=1.5,
            position=1,
        )
        TeachingSessionActivity.objects.create(
            teaching_session=session,
            name="Tự học (Self-study)",
            content="Đọc slide và làm bài tập",
            hours=6.0,
            position=2,
        )

        self.assertEqual(session.session_activities.count(), 3)
        serialized = TeachingSessionSerializer(session).data
        acts_by_name = {a["name"]: a for a in serialized["session_activities"]}
        self.assertEqual(
            acts_by_name["Hoạt động trên lớp (Offline)"]["content"],
            "Nghe giảng và thảo luận",
        )
        self.assertEqual(acts_by_name["Hoạt động trên lớp (Offline)"]["hours"], 3.0)
        self.assertEqual(acts_by_name["Hoạt động trực tuyến (Online)"]["hours"], 1.5)
        self.assertEqual(acts_by_name["Tự học (Self-study)"]["hours"], 6.0)

    def test_serializer_update_teaching_schedule_syncs_and_prunes_activities(self):
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        payload = [
            {
                "schedule_group": {"id": self.schedule_group.id},
                "teaching_sessions": [
                    {
                        "session_no": 1,
                        "content": "Buổi 1 khởi tạo",
                        "session_activities": [
                            {
                                "name": "Hoạt động trên lớp (Offline)",
                                "content": "Thuyết giảng tại lớp",
                                "hours": 3.0,
                            },
                            {
                                "name": "Tự học (Self-study)",
                                "content": "Đọc tài liệu trước",
                                "hours": 6.0,
                            },
                        ],
                    }
                ],
            }
        ]
        serializer._update_teaching_schedule(self.syllabus, payload)
        session = TeachingSession.objects.get(syllabus=self.syllabus, session_no=1)
        self.assertEqual(session.session_activities.count(), 2)

        update_payload = [
            {
                "schedule_group": {"id": self.schedule_group.id},
                "teaching_sessions": [
                    {
                        "id": session.id,
                        "session_no": 1,
                        "content": "Buổi 1 cập nhật",
                        "session_activities": [
                            {
                                "name": "Hoạt động trực tuyến (Online)",
                                "content": "Học trực tuyến Zoom",
                                "hours": 2.0,
                            }
                        ],
                    }
                ],
            }
        ]
        serializer._update_teaching_schedule(self.syllabus, update_payload)
        session.refresh_from_db()
        self.assertEqual(session.content, "Buổi 1 cập nhật")
        self.assertEqual(session.session_activities.count(), 1)
        remaining = session.session_activities.first()
        self.assertEqual(remaining.name, "Hoạt động trực tuyến (Online)")
        self.assertEqual(remaining.content, "Học trực tuyến Zoom")
        self.assertEqual(remaining.hours, 2.0)

    def test_schedule_renderer_and_data_mapper_with_dynamic_activities(self):
        item_data = {
            "session_no": 1,
            "content": "Nội dung bài học",
            "schedule_group": {"name": "Lớp buổi sáng"},
            "session_activities": [
                {
                    "name": "Hoạt động trên lớp (Offline)",
                    "content": "Hoạt động trực tiếp",
                    "hours": 2.0,
                },
                {
                    "name": "Hoạt động trực tuyến (Online)",
                    "content": "Hoạt động online",
                    "hours": 1.0,
                },
                {
                    "name": "Tự học (Self-study)",
                    "content": "Tự học ở nhà",
                    "hours": 5.0,
                },
            ],
        }
        off_act, off_hrs = ScheduleSubRenderer._extract_activity_data(item_data, "offline")
        self.assertEqual(off_act, "Hoạt động trực tiếp")
        self.assertEqual(off_hrs, 2.0)

        on_act, on_hrs = ScheduleSubRenderer._extract_activity_data(item_data, "online")
        self.assertEqual(on_act, "Hoạt động online")
        self.assertEqual(on_hrs, 1.0)

        self_act, self_hrs = ScheduleSubRenderer._extract_activity_data(item_data, "self_study")
        self.assertEqual(self_act, "Tự học ở nhà")
        self.assertEqual(self_hrs, 5.0)

        ctx = {}
        _extract_schedule_sub([item_data], ctx)
        mapped = ctx["TEACHING_SESSIONS"][0]
        self.assertEqual(len(mapped["session_activities"]), 3)
        self.assertEqual(mapped["session_activities"][0]["name"], "Hoạt động trên lớp (Offline)")
        self.assertEqual(mapped["session_activities"][1]["hours"], 1.0)
        self.assertEqual(mapped["session_activities"][2]["hours"], 5.0)

    def test_per_schedule_group_validation_allows_session_1_in_each_class(self):
        evening_group = ScheduleGroup.objects.create(name="Lớp buổi chiều")
        practice_group = ScheduleGroup.objects.create(name="Thực hành")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        payload = [
            {
                "schedule_group": {"id": self.schedule_group.id, "name": "Lớp buổi sáng"},
                "teaching_sessions": [
                    {"session_no": 1, "content": "Sáng - Buổi 1"},
                    {"session_no": 2, "content": "Sáng - Buổi 2"},
                ],
            },
            {
                "schedule_group": {"id": evening_group.id, "name": "Lớp buổi chiều"},
                "teaching_sessions": [
                    {"session_no": 1, "content": "Chiều - Buổi 1"},
                ],
            },
            {
                "schedule_group": {"id": practice_group.id, "name": "Thực hành"},
                "teaching_sessions": [
                    {"session_no": 1, "content": "Thực hành - Buổi 1"},
                ],
            },
        ]
        serializer._update_teaching_schedule(self.syllabus, payload)
        self.assertEqual(TeachingSession.objects.filter(syllabus=self.syllabus).count(), 4)
        self.assertEqual(
            TeachingSession.objects.filter(syllabus=self.syllabus, session_no=1).count(),
            3,
        )

    def test_template_block_batch_save_custom_activities_and_clone_isolation(self):
        admin_user = User.objects.create_superuser(
            username="admin_act_pos", password="password", email="admin_act@ou.edu.vn"
        )
        self.client.force_authenticate(user=admin_user)

        block = TemplateBlock.objects.create(
            template=self.template,
            code="teaching_sessions",
            name="Kế hoạch giảng dạy",
            block_type="reference",
            config={"code": "teaching_sessions", "table_code": "teaching_sessions"},
        )

        save_res = self.client.post(
            f"/blocks/{block.id}/batch-save/",
            {
                "config": {
                    "code": "teaching_sessions",
                    "table_code": "teaching_sessions",
                    "activity_types": [
                        {"name": "Tự học (Self-study)"},
                        {"name": "Thực hành phòng Lab"},
                    ],
                }
            },
            format="json",
        )
        self.assertEqual(save_res.status_code, status.HTTP_200_OK)
        saved_acts = save_res.data["block"]["config"]["activity_types"]
        self.assertEqual(len(saved_acts), 2)
        self.assertEqual(saved_acts[1]["name"], "Thực hành phòng Lab")

        detail_data = SyllabusDetailSerializer(self.syllabus).data
        self.assertEqual(
            [a["name"] for a in detail_data["teaching_activity_types"]],
            ["Tự học (Self-study)", "Thực hành phòng Lab"],
        )

        clone_res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            {"new_name": "Template Clone Act", "new_version": "v2.0"},
            format="json",
        )
        self.assertEqual(clone_res.status_code, status.HTTP_201_CREATED)
        cloned_tpl_id = clone_res.data["id"]
        cloned_block = TemplateBlock.objects.get(
            template_id=cloned_tpl_id, code="teaching_sessions"
        )
        self.assertEqual(
            [a["name"] for a in cloned_block.config.get("activity_types", [])],
            ["Tự học (Self-study)", "Thực hành phòng Lab"],
        )

    def test_schedule_renderer_dynamic_columns_add_and_remove_activity(self):
        doc_two = Document()
        sub_two = {
            "code": "teaching_sessions",
            "_block_config": {
                "activity_types": [
                    {"name": "Tự học (Self-study)"},
                    {"name": "Hoạt động trên lớp (Offline)"},
                ]
            },
            "reference_data": [
                {
                    "session_no": 1,
                    "content": "Bài 1",
                    "schedule_group": {"name": "Lớp buổi sáng"},
                    "session_activities": [
                        {"name": "Tự học (Self-study)", "content": "Đọc sách", "hours": 6},
                        {"name": "Hoạt động trên lớp (Offline)", "content": "Giảng bài", "hours": 3},
                    ],
                }
            ],
        }
        ScheduleSubRenderer().render(doc_two, sub_two, {})
        tbl_two = doc_two.tables[0]
        self.assertEqual(len(tbl_two.columns), 9)
        self.assertEqual(tbl_two.rows[4].cells[3].text, "Đọc sách")
        self.assertEqual(tbl_two.rows[4].cells[4].text, "6")
        self.assertEqual(tbl_two.rows[4].cells[5].text, "Giảng bài")
        self.assertEqual(tbl_two.rows[4].cells[6].text, "3")
        self.assertEqual(tbl_two.rows[-1].cells[4].text, "6")
        self.assertEqual(tbl_two.rows[-1].cells[6].text, "3")

        doc_four = Document()
        sub_four = {
            "code": "teaching_sessions",
            "_block_config": {
                "activity_types": [
                    {"name": "Tự học (Self-study)"},
                    {"name": "Hoạt động trên lớp (Offline)"},
                    {"name": "Hoạt động trực tuyến (Online)"},
                    {"name": "Thảo luận Seminar"},
                ]
            },
            "reference_data": [
                {
                    "session_no": 1,
                    "content": "Bài Lab",
                    "schedule_group": {"name": "Lớp buổi sáng"},
                    "session_activities": [
                        {"name": "Thảo luận Seminar", "content": "Seminar nhóm", "hours": 4.5},
                    ],
                }
            ],
        }
        ScheduleSubRenderer().render(doc_four, sub_four, {})
        tbl_four = doc_four.tables[0]
        self.assertEqual(len(tbl_four.columns), 13)
        self.assertEqual(tbl_four.cell(1, 9).text, "Thảo luận Seminar")
        self.assertEqual(tbl_four.rows[4].cells[9].text, "Seminar nhóm")
        self.assertEqual(tbl_four.rows[4].cells[10].text, "4.5")
        self.assertEqual(tbl_four.rows[-1].cells[10].text, "4.5")
