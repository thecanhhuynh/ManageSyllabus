import re
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from services.notify_service import NotifyService
from syllabuses.models import (
    Credit,
    CustomColumn,
    Faculty,
    Lecturer,
    Notification,
    Subject,
    Syllabus,
    TemplateBlock,
    TemplateSyllabus,
    User,
)


class TemplateEditNotifyUnitPositiveTestCase(TestCase):
    """Unit tests positive cho style-config, CustomColumn, bulk-spacing và NotifyService."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Notify")
        self.specialist = User.objects.create_user(
            username="specialist_ntf_pos",
            password="Password123!",
            email="spec_ntf_pos@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer_user = User.objects.create_user(
            username="lecturer_ntf_pos",
            password="Password123!",
            email="lec_ntf_pos@ou.edu.vn",
            user_role="lecturer",
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            faculty=self.faculty,
        )
        self.credit = Credit.objects.create(
            number_theory=2,
            number_practice=1,
            hour_self_study=60,
        )
        self.subject = Subject.objects.create(
            code="NTF101",
            name="Mon Notify",
            credit=self.credit,
        )
        self.active_template = TemplateSyllabus.objects.create(
            name="Template Active Ntf",
            version="v1.0",
            is_active=True,
        )
        self.draft_template = TemplateSyllabus.objects.create(
            name="Template Draft Ntf",
            version="v0.1",
            is_active=False,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.specialist)

    @patch("syllabuses.views.NotifyService.notify_template_lecturers")
    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_patch_style_config_draft_with_notify_true_skips_notifications(
        self, mock_updated, mock_lecturers
    ):
        res = self.client.patch(
            f"/templates/{self.draft_template.id}/style-config/",
            data={"block_layout": {"blocks": []}, "notify": True},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        mock_updated.assert_not_called()
        mock_lecturers.assert_not_called()

    @patch("syllabuses.views.NotifyService.notify_template_lecturers")
    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_patch_style_config_active_with_notify_false_skips_notifications(
        self, mock_updated, mock_lecturers
    ):
        res = self.client.patch(
            f"/templates/{self.active_template.id}/style-config/",
            data={"block_layout": {"blocks": []}, "notify": False},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        mock_updated.assert_not_called()
        mock_lecturers.assert_not_called()

    @patch("syllabuses.views.NotifyService.notify_template_lecturers")
    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_patch_style_config_active_with_notify_true_triggers_notifications(
        self, mock_updated, mock_lecturers
    ):
        res = self.client.patch(
            f"/templates/{self.active_template.id}/style-config/",
            data={
                "block_layout": {"label_overrides": {"credit": {"credit_total": "TC"}}},
                "notify": True,
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        mock_updated.assert_called_once()
        mock_lecturers.assert_called_once_with(
            self.active_template,
            action_label="vừa được cập nhật",
        )

    @patch("services.notify_service._redis_client")
    def test_notify_template_lecturers_creates_distinct_notifications_per_syllabus(
        self, mock_redis
    ):
        Syllabus.objects.create(
            name="DC 1",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.active_template,
        )
        Syllabus.objects.create(
            name="DC 2",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.active_template,
        )
        created = NotifyService.notify_template_lecturers(self.active_template)
        self.assertEqual(len(created), 2)
        self.assertEqual(
            Notification.objects.filter(recipient=self.lecturer_user).count(),
            2,
        )
        self.assertEqual(mock_redis.publish.call_count, 2)

    @patch("services.notify_service._redis_client")
    def test_notify_users_redis_failure_still_persists_db_notification(self, mock_redis):
        mock_redis.publish.side_effect = ConnectionError("Redis unavailable")
        created = NotifyService.notify_users(
            [
                {
                    "recipient_id": self.lecturer_user.id,
                    "message": "Cap nhat template",
                    "redirect_url": "/syllabuses/1",
                }
            ]
        )
        self.assertEqual(len(created), 1)
        self.assertTrue(
            Notification.objects.filter(recipient=self.lecturer_user).exists()
        )

    def test_custom_column_generates_standard_key_allows_10_and_soft_deletes(self):
        for idx in range(9):
            CustomColumn.objects.create(
                template=self.active_template,
                table_code="credit",
                column_key=f"custom_credit_{idx + 1:03d}",
                column_label=f"Cot {idx + 1}",
                position=idx + 1,
                is_active=True,
            )
        create_res = self.client.post(
            f"/templates/{self.active_template.id}/custom-columns/",
            data={"table_code": "credit", "column_label": "Cot 10"},
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        self.assertRegex(create_res.data["column_key"], r"^custom_credit_\d{3}$")

        col_id = create_res.data["id"]
        del_res = self.client.delete(f"/custom-columns/{col_id}/")
        self.assertIn(del_res.status_code, (200, 204))
        col_obj = CustomColumn.objects.get(id=col_id)
        self.assertFalse(col_obj.is_active)

    def test_bulk_spacing_and_rollback_restores_original_style_config(self):
        block = TemplateBlock.objects.create(
            template=self.active_template,
            code="BLK_001",
            name="Mo ta",
            block_type="text",
            xml_template="<w:p/>",
            style_config={
                "title_style": {"space_before_pt": 6},
                "content_style": {"space_after_pt": 4},
            },
            position=1,
            is_active=True,
        )
        apply_res = self.client.post(
            f"/templates/{self.active_template.id}/bulk-spacing/",
            data={
                "scope": "all",
                "title_style": {"space_before_pt": 12},
                "content_style": {"space_after_pt": 10},
            },
            format="json",
        )
        self.assertEqual(apply_res.status_code, 200)
        block.refresh_from_db()
        self.assertEqual(block.style_config["title_style"]["space_before_pt"], 12)

        rollback_res = self.client.post(
            f"/templates/{self.active_template.id}/rollback-bulk-spacing/",
            format="json",
        )
        self.assertEqual(rollback_res.status_code, 200)
        block.refresh_from_db()
        self.assertEqual(block.style_config["title_style"]["space_before_pt"], 6)
        self.assertEqual(block.style_config["content_style"]["space_after_pt"], 4)
