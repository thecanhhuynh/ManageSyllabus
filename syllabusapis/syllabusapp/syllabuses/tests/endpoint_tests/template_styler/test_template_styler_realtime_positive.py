from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from handlers.block_style_validator import get_default_block_layout
from syllabuses.models import (
    CustomColumn,
    Notification,
    TemplateBlock,
    TemplateMainSection,
    TemplateSyllabus,
    User,
)


class TemplateStylerRealtimeEndpointPositiveTestCase(TestCase):
    """Endpoint tests positive phủ đầy đủ Template Styler, Blocks, CustomColumns, Notifications."""

    def setUp(self):
        self.specialist = User.objects.create_user(
            username="spec_ts_ep_pos",
            password="Password123!",
            email="spec_ts@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer = User.objects.create_user(
            username="lec_ts_ep_pos",
            password="Password123!",
            email="lec_ts@ou.edu.vn",
            user_role="lecturer",
        )
        self.template = TemplateSyllabus.objects.create(
            name="Template Styler EP",
            version="v1.0",
            is_active=True,
        )
        self.main_sec = TemplateMainSection.objects.create(
            template=self.template, name="Muc 1", code="M1", position=1
        )
        self.block = TemplateBlock.objects.create(
            template=self.template,
            code="BLK_EP_1",
            name="Mo ta",
            block_type="text",
            xml_template="<w:p/>",
            style_config={"title_style": {"space_before_pt": 6}},
            position=1,
            is_active=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.specialist)

    def test_list_templates_with_query_and_get_blocks_and_control_fields(self):
        list_res = self.client.get("/templates/?q=Styler")
        self.assertEqual(list_res.status_code, 200)
        self.assertGreaterEqual(len(list_res.data["results"]), 1)

        blocks_res = self.client.get(f"/templates/{self.template.id}/blocks/")
        self.assertEqual(blocks_res.status_code, 200)

        fields_res = self.client.get(f"/templates/{self.template.id}/control-fields/")
        self.assertEqual(fields_res.status_code, 200)

    def test_clone_template_endpoint_creates_draft_child(self):
        res = self.client.post(
            f"/templates/{self.template.id}/clone/",
            data={"new_name": "Template Cloned EP", "new_version": "v2.0"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        cloned = TemplateSyllabus.objects.get(name="Template Cloned EP", version="v2.0")
        self.assertEqual(cloned.parent_id, self.template.id)
        self.assertFalse(cloned.is_active)

    def test_get_style_config_and_update_main_section_style(self):
        res = self.client.get(f"/templates/{self.template.id}/style-config/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("block_layout", res.data)

        ms_res = self.client.patch(
            f"/templates/{self.template.id}/main-sections/{self.main_sec.id}/style/",
            data={"style_config": {"bold": True, "font_size": 14}},
            format="json",
        )
        self.assertEqual(ms_res.status_code, 200)

    def test_header_footer_get_patch_and_delete_logo(self):
        payload = {
            "header": {"rows": [{"cells": [{"text": "TRUONG DAI HOC MO"}]}]},
            "footer": {
                "date_line": {
                    "text": "Thành phố Hồ Chí Minh, ngày {DD} tháng {MM} năm {YYYY}"
                }
            },
        }
        patch_res = self.client.patch(
            f"/templates/{self.template.id}/header-footer/",
            data=payload,
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)

        get_res = self.client.get(f"/templates/{self.template.id}/header-footer/")
        self.assertEqual(get_res.status_code, 200)
        self.assertIn("header", get_res.data)

        del_logo_res = self.client.delete(f"/templates/{self.template.id}/delete-logo/")
        self.assertIn(del_logo_res.status_code, (200, 404))

    def test_bulk_spacing_dry_run_apply_and_rollback_flow(self):
        dry_res = self.client.post(
            f"/templates/{self.template.id}/bulk-spacing/",
            data={"scope": "all", "dry_run": True, "title_style": {"space_before_pt": 18}},
            format="json",
        )
        self.assertEqual(dry_res.status_code, 200)
        self.assertTrue(dry_res.data["dry_run"])

        apply_res = self.client.post(
            f"/templates/{self.template.id}/bulk-spacing/",
            data={"scope": "all", "title_style": {"space_before_pt": 14}},
            format="json",
        )
        self.assertEqual(apply_res.status_code, 200)
        self.block.refresh_from_db()
        self.assertEqual(self.block.style_config["title_style"]["space_before_pt"], 14)

        rb_res = self.client.post(
            f"/templates/{self.template.id}/rollback-bulk-spacing/"
        )
        self.assertEqual(rb_res.status_code, 200)
        self.block.refresh_from_db()
        self.assertEqual(self.block.style_config["title_style"]["space_before_pt"], 6)

    def test_block_batch_save_updates_style_config_atomically(self):
        res = self.client.post(
            f"/templates/{self.template.id}/blocks/{self.block.id}/batch-save/",
            data={"style_config": {"title_style": {"bold": True, "space_before_pt": 8}}},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.block.refresh_from_db()
        self.assertTrue(self.block.style_config["title_style"]["bold"])

    def test_custom_column_create_patch_immutable_key_and_soft_delete(self):
        create_res = self.client.post(
            f"/templates/{self.template.id}/custom-columns/",
            data={"table_code": "credit", "column_label": "Cot Moi"},
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        col_id = create_res.data["id"]
        orig_key = create_res.data["column_key"]

        patch_res = self.client.patch(
            f"/custom-columns/{col_id}/",
            data={"column_label": "Cot Da Doi", "column_key": "hacked_key"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        col = CustomColumn.objects.get(id=col_id)
        self.assertEqual(col.column_label, "Cot Da Doi")
        self.assertEqual(col.column_key, orig_key)

        del_res = self.client.delete(f"/custom-columns/{col_id}/")
        self.assertIn(del_res.status_code, (200, 204))
        col.refresh_from_db()
        self.assertFalse(col.is_active)

    @patch("syllabuses.views.NotifyService.notify_template_lecturers")
    @patch("syllabuses.views.NotifyService.notify_template_updated")
    def test_publish_style_endpoint_updates_timestamp_and_notifies(
        self, mock_updated, mock_lecturers
    ):
        res = self.client.post(
            f"/templates/{self.template.id}/publish-style/",
            data={"block_layout": get_default_block_layout()},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("layout_published_at", res.data)
        mock_updated.assert_called_once()
        mock_lecturers.assert_called_once()

    def test_notifications_list_mark_read_and_read_all_flow(self):
        n1 = Notification.objects.create(
            recipient=self.lecturer,
            message="Thong bao 1",
            redirect_url="/syllabuses/1",
            is_read=False,
        )
        Notification.objects.create(
            recipient=self.lecturer,
            message="Thong bao 2",
            redirect_url="/syllabuses/2",
            is_read=False,
        )
        self.client.force_authenticate(user=self.lecturer)

        list_res = self.client.get("/notifications/?page=1&page_size=10")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.data["unread_count"], 2)

        read_res = self.client.patch(f"/notifications/{n1.id}/read/")
        self.assertEqual(read_res.status_code, 200)
        self.assertEqual(read_res.data["unread_count"], 1)

        all_res = self.client.post("/notifications/read-all/")
        self.assertEqual(all_res.status_code, 200)
        self.assertEqual(all_res.data["unread_count"], 0)
