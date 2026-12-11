from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import CustomColumn, TemplateSyllabus, User


class TemplateEditNotifyUnitNegativeTestCase(TestCase):
    """Unit tests negative cho giới hạn CustomColumn, style-config, SSE auth và RBAC."""

    def setUp(self):
        self.specialist = User.objects.create_user(
            username="specialist_ntf_neg",
            password="Password123!",
            email="spec_ntf_neg@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer = User.objects.create_user(
            username="lecturer_ntf_neg",
            password="Password123!",
            email="lec_ntf_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Ntf Neg",
            version="v1.0",
            is_active=True,
        )
        self.client = APIClient()

    def test_create_11th_custom_column_returns_400(self):
        for idx in range(10):
            CustomColumn.objects.create(
                template=self.template,
                table_code="credit",
                column_key=f"custom_credit_{idx + 1:03d}",
                column_label=f"Cot {idx + 1}",
                position=idx + 1,
                is_active=True,
            )
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/custom-columns/",
            data={"table_code": "credit", "column_label": "Cot 11"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_patch_style_config_non_dict_layout_returns_400(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.patch(
            f"/templates/{self.template.id}/style-config/",
            data={"block_layout": ["invalid"]},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_sse_sync_stream_without_token_returns_401(self):
        res = self.client.get("/sse/sync-stream/")
        self.assertEqual(res.status_code, 401)

    def test_sse_sync_stream_with_invalid_token_returns_401(self):
        res = self.client.get("/sse/sync-stream/?token=invalid_token_123")
        self.assertEqual(res.status_code, 401)

    def test_lecturer_patch_style_config_returns_403(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.patch(
            f"/templates/{self.template.id}/style-config/",
            data={"block_layout": {}},
            format="json",
        )
        self.assertEqual(res.status_code, 403)

    def test_lecturer_bulk_spacing_returns_403(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post(
            f"/templates/{self.template.id}/bulk-spacing/",
            data={"scope": "all", "title": {"space_before": 10}},
            format="json",
        )
        self.assertEqual(res.status_code, 403)
