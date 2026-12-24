import json
from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase

from services.realtime.notify_service import NotifyService
from services.template.synchronize_service import (
    SelectionSyncStrategy,
    TableSyncStrategy,
    TemplateSyncService,
    TextSyncStrategy,
)
from services.auth.user_service import UserService
from syllabuses.models import (
    AttributeGroup,
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    SelectionSubSection,
    Subject,
    Syllabus,
    TableSubSection,
    TemplateBlock,
    TemplateMainSection,
    TemplateSelectionSubSection,
    TemplateSyllabus,
    TemplateTableSubSection,
    TemplateTextSubSection,
    TextSubSection,
    User,
)


class CoreServicesNegativeTestCase(TestCase):
    """Kiểm thử negative & mock failure cho NotifyService, TemplateSyncService và UserService."""

    @patch("services.realtime.notify_service._redis_client")
    def test_notify_template_updated_swallows_redis_connection_error(self, mock_redis):
        mock_redis.publish.side_effect = ConnectionError("Redis unavailable")

        NotifyService.notify_template_updated(1, "Template 2025", {"k": "v"})

        mock_redis.publish.assert_called_once()

    @patch("services.template.synchronize_service.redis_client")
    def test_template_sync_handles_zero_linked_syllabuses(self, mock_redis):
        template = TemplateSyllabus.objects.create(name="T_Empty", version="v1.0", is_active=False)

        TemplateSyncService.sync(template)

        mock_redis.publish.assert_called_once()

    def test_table_sync_strategy_returns_empty_schema_when_missing_everywhere(self):
        template = TemplateSyllabus.objects.create(name="T_NoSchema", version="v1.0", is_active=False)
        tpl_main = TemplateMainSection.objects.create(
            template=template, name="M1", code="m1", position=1
        )
        tpl_tbl = TemplateTableSubSection.objects.create(
            main_section=tpl_main, name="T", code="no_schema_tbl", type="table", position=1, table_schema=None
        )

        schema = TableSyncStrategy()._get_template_schema(tpl_tbl)
        self.assertEqual(schema, {"columns": [], "rows": []})

    def test_register_user_rejects_invalid_username_and_weak_password(self):
        res_bad_user, code_bad_user = UserService.register_user(
            {"username": "bad@name!", "password": "StrongPassword123!"}
        )
        self.assertEqual(code_bad_user, 400)
        self.assertFalse(User.objects.filter(username="bad@name!").exists())

        res_weak_pw, code_weak_pw = UserService.register_user(
            {"username": "weak_pw_user", "password": "123"}
        )
        self.assertEqual(code_weak_pw, 400)
        self.assertFalse(User.objects.filter(username="weak_pw_user").exists())

    @patch("syllabuses.serializer.Lecturer.objects.create", side_effect=DatabaseError("DB fail"))
    def test_register_user_rolls_back_user_when_lecturer_creation_fails(self, _mock_create):
        result, status_code = UserService.register_user(
            {
                "username": "rollback_lec_01",
                "password": "StrongPassword123!",
                "email": "rb@ou.edu.vn",
            }
        )

        self.assertEqual(status_code, 400)
        self.assertFalse(User.objects.filter(username="rollback_lec_01").exists())


class ServicesCoreExtendedNegativeTestCase(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT SvcComplete")
        self.user = User.objects.create_user(
            username="lec_svc_cmp", password="StrongPassword123!", user_role="user"
        )
        self.lecturer = Lecturer.objects.create(user=self.user, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=45)
        self.subject = Subject.objects.create(name="Mạng máy tính", code="NET101", credit=self.credit)
        self.tpl = TemplateSyllabus.objects.create(name="Tpl Svc", version="1.0", is_active=True)
        self.tpl_main = TemplateMainSection.objects.create(
            template=self.tpl, name="Phần 1", code="sec_1", position=1
        )
        self.syllabus = Syllabus.objects.create(
            name="NET101 Syl",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.tpl,
            revision=3,
        )
        self.main_sec = MainSection.objects.create(
            syllabus=self.syllabus, name="Phần 1", code="sec_1", position=1
        )

    @patch("services.realtime.notify_service._redis_client")
    def test_notify_template_updated_without_label_overrides(self, mock_redis):
        NotifyService.notify_template_updated(1, "T2025", None)
        _, raw = mock_redis.publish.call_args[0]
        self.assertNotIn("label_overrides", json.loads(raw))

    def test_build_style_updated_payload_omits_empty_dict(self):
        payload = NotifyService._build_style_updated_payload(2, "CNTT", {})
        self.assertNotIn("label_overrides", payload)

    @patch("services.template.synchronize_service.redis_client")
    def test_sync_template_with_zero_syllabuses(self, mock_redis):
        empty_tpl = TemplateSyllabus.objects.create(name="Empty Tpl", version="1.0", is_active=False)
        mock_redis.publish.reset_mock()
        TemplateSyncService.sync(empty_tpl)
        mock_redis.publish.assert_called_once()

    def test_sync_single_syllabus_skips_missing_target_main(self):
        orphan_tpl_main = TemplateMainSection.objects.create(
            template=self.tpl, name="Orphan", code="sec_orphan", position=9
        )
        MainSection.objects.filter(syllabus=self.syllabus, code="sec_orphan").delete()
        TemplateSyncService._sync_single_syllabus(self.syllabus, [orphan_tpl_main], [])
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.revision, 4)

    def test_text_sync_create_empty_display_mode_defaults_textarea(self):
        tpl_sub = TemplateTextSubSection.objects.create(
            main_section=self.tpl_main,
            name="Ghi chú",
            code="note_1",
            type="text",
            position=1,
            display_mode="",
            place_holder="Nhập...",
        )
        TextSyncStrategy().create(self.main_sec, tpl_sub)
        created = TextSubSection.objects.get(main_section=self.main_sec, code="note_1")
        self.assertEqual(created.display_mode, "textarea")

    def test_table_sync_fallback_to_template_block_schema(self):
        tpl_sub = TemplateTableSubSection.objects.create(
            main_section=self.tpl_main,
            name="Bảng Fallback",
            code="tbl_fb",
            type="table",
            position=1,
            table_schema={"columns": ["X"], "rows": []},
        )
        schema = TableSyncStrategy()._get_template_schema(tpl_sub)
        self.assertEqual(schema, {"columns": ["X"], "rows": []})

    def test_table_sync_no_schema_returns_empty_dict(self):
        tpl_sub = TemplateTableSubSection.objects.create(
            main_section=self.tpl_main,
            name="Bảng Rỗng",
            code="tbl_empty",
            type="table",
            position=1,
            table_schema={},
        )
        self.assertEqual(TableSyncStrategy()._get_template_schema(tpl_sub), {"columns": [], "rows": []})

    def test_user_service_rejects_special_chars_username(self):
        data, code = UserService.register_user(
            {
                "username": "user@!#",
                "password": "StrongPassword123!",
                "email": "bad@ou.edu.vn",
                "first_name": "Bad",
                "last_name": "User",
            }
        )
        self.assertEqual(code, 400)
        self.assertFalse(User.objects.filter(username="user@!#").exists())

