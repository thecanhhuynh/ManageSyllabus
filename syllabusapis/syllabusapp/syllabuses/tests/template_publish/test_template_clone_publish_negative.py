from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import TemplateSyllabus, User


class TemplateClonePublishUnitNegativeTestCase(TestCase):
    """Unit tests negative cho clone_template, publish_style và RBAC."""

    def setUp(self):
        self.specialist = User.objects.create_user(
            username="specialist_pub_neg",
            password="Password123!",
            email="spec_pub_neg@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer = User.objects.create_user(
            username="lecturer_pub_neg",
            password="Password123!",
            email="lec_pub_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Goc Neg",
            version="v1.0",
            is_active=True,
        )
        self.client = APIClient()

    def test_clone_template_duplicate_name_and_version_returns_400(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            data={"new_name": "Mau Goc Neg", "new_version": "v1.0"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_clone_template_nonexistent_id_returns_404(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post("/templates/999999/clone/", format="json")
        self.assertEqual(res.status_code, 404)

    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_publish_style_invalid_block_layout_returns_400_without_notify(
        self, mock_notify
    ):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/publish-style/",
            data={"block_layout": "not-a-dict"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        mock_notify.assert_not_called()

    def test_lecturer_clone_template_returns_403(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            data={"new_name": "Hack", "new_version": "v9.0"},
            format="json",
        )
        self.assertEqual(res.status_code, 403)

    def test_lecturer_publish_style_returns_403(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post(
            f"/templates/{self.template.id}/publish-style/",
            data={"block_layout": {}},
            format="json",
        )
        self.assertEqual(res.status_code, 403)
