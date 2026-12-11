from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import CustomColumn, Notification, TemplateSyllabus, User


class TemplateStylerRealtimeEndpointNegativeTestCase(TestCase):
    """Endpoint tests negative cho clone, upload-docx, custom-column limit, rollback, IDOR và SSE."""

    def setUp(self):
        self.specialist = User.objects.create_user(
            username="spec_ts_ep_neg",
            password="Password123!",
            email="spec_ts_neg@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer_a = User.objects.create_user(
            username="lec_a_ts_neg",
            password="Password123!",
            email="leca_ts_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.lecturer_b = User.objects.create_user(
            username="lec_b_ts_neg",
            password="Password123!",
            email="lecb_ts_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Styler Neg",
            version="v1.0",
            is_active=True,
        )
        self.client = APIClient()

    def test_clone_template_duplicate_or_missing_returns_400_and_404(self):
        self.client.force_authenticate(user=self.specialist)
        dup_res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            data={"new_name": "Template Styler Neg", "new_version": "v1.0"},
            format="json",
        )
        self.assertEqual(dup_res.status_code, 400)
        self.assertEqual(
            self.client.post("/templates/999999/clone/", format="json").status_code,
            404,
        )

    def test_upload_docx_invalid_extension_returns_400(self):
        self.client.force_authenticate(user=self.specialist)
        fake_txt = SimpleUploadedFile(
            "malicious.txt", b"not a docx", content_type="text/plain"
        )
        res = self.client.post(
            f"/templates/{self.template.id}/upload-docx/",
            data={"file": fake_txt},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)

    def test_header_footer_invalid_date_line_returns_400(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.patch(
            f"/templates/{self.template.id}/header-footer/",
            data={"footer": {"date_line": {"text": "Ngay 01/12/2026"}}},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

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

    def test_rollback_bulk_spacing_without_backup_returns_404(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/rollback-bulk-spacing/"
        )
        self.assertEqual(res.status_code, 404)

    def test_bulk_spacing_empty_payload_returns_400(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/bulk-spacing/",
            data={"scope": "all"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_batch_save_nonexistent_block_returns_404(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(
            f"/templates/{self.template.id}/blocks/999999/batch-save/",
            data={"style_config": {}},
            format="json",
        )
        self.assertEqual(res.status_code, 404)

    def test_notification_mark_read_other_users_notification_returns_404(self):
        other_notif = Notification.objects.create(
            recipient=self.lecturer_b,
            message="Bi mat",
            redirect_url="/syllabuses/9",
        )
        self.client.force_authenticate(user=self.lecturer_a)
        res = self.client.patch(f"/notifications/{other_notif.id}/read/")
        self.assertEqual(res.status_code, 404)

    def test_sse_sync_stream_missing_or_invalid_token_returns_401(self):
        self.assertEqual(self.client.get("/sse/sync-stream/").status_code, 401)
        self.assertEqual(
            self.client.get("/sse/sync-stream/?token=bad_token").status_code, 401
        )

    def test_lecturer_modify_template_endpoints_return_403(self):
        self.client.force_authenticate(user=self.lecturer_a)
        self.assertEqual(
            self.client.patch(
                f"/templates/{self.template.id}/style-config/",
                data={"block_layout": {}},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/templates/{self.template.id}/custom-columns/",
                data={"table_code": "credit", "column_label": "Hack"},
                format="json",
            ).status_code,
            403,
        )
