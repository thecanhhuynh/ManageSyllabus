from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    TemplateMainSection,
    TemplateSyllabus,
    TemplateTextSubSection,
    User,
)


class TemplateClonePublishUnitPositiveTestCase(TestCase):
    """Unit tests positive cho clone_template và publish_style."""

    def setUp(self):
        self.specialist = User.objects.create_user(
            username="specialist_pub_pos",
            password="Password123!",
            email="spec_pub_pos@ou.edu.vn",
            user_role="specialist",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Goc Pub",
            version="v1.0",
            is_active=True,
            block_layout={"label_overrides": {"credit": {"credit_total": "Tong TC"}}},
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template,
            name="Muc 1",
            code="MAIN_1",
            position=1,
        )
        TemplateTextSubSection.objects.create(
            main_section=self.main_sec,
            name="Mo ta",
            code="SUB_1",
            type="text",
            position=1,
            place_holder="Nhap mo ta",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.specialist)

    def test_clone_template_with_custom_name_and_version_creates_draft_copy(self):
        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            data={"new_name": "Mau 2026", "new_version": "v2.0"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        cloned = TemplateSyllabus.objects.get(name="Mau 2026", version="v2.0")
        self.assertEqual(cloned.parent_id, self.template.id)
        self.assertFalse(cloned.is_active)
        self.assertEqual(cloned.main_sections.count(), 1)

    def test_clone_template_without_payload_generates_copy_version(self):
        res = self.client.post(f"/templates/{self.template.id}/clone/", format="json")
        self.assertEqual(res.status_code, 201)
        cloned = TemplateSyllabus.objects.get(
            name="Mau Goc Pub",
            version="v1.0_copy",
        )
        self.assertEqual(cloned.parent_id, self.template.id)
        self.assertFalse(cloned.is_active)

    @patch("syllabuses.views.NotifyService.notify_template_lecturers")
    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_publish_style_valid_layout_activates_and_notifies(
        self, mock_notify_updated, mock_notify_lecturers
    ):
        draft_tpl = TemplateSyllabus.objects.create(
            name="Mau Draft Pub",
            version="v1.1",
            is_active=False,
        )
        from handlers.block_style_validator import get_default_block_layout

        valid_layout = get_default_block_layout()
        valid_layout["label_overrides"] = {"credit": {"credit_total": "Tong tin chi"}}
        res = self.client.post(
            f"/templates/{draft_tpl.id}/publish-style/",
            data={"block_layout": valid_layout},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        draft_tpl.refresh_from_db()
        self.assertTrue(draft_tpl.is_active)
        self.assertIsNotNone(draft_tpl.layout_published_at)
        mock_notify_updated.assert_called_once()
        mock_notify_lecturers.assert_called_once_with(
            draft_tpl,
            action_label="vừa được ban hành",
        )
