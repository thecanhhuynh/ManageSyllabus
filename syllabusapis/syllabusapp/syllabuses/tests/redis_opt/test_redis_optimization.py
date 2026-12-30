import io
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from services.cache.cache_service import CatalogCacheService
from services.cache.distributed_lock import RedisDistributedLock
from services.cache.docx_cache_service import DocxCacheService
from services.realtime.notify_service import NotifyService
from syllabuses.models import (
    AttributeGroup,
    AttributeValue,
    Credit,
    Faculty,
    Lecturer,
    Notification,
    Subject,
    Syllabus,
    TemplateBlock,
    TemplateSyllabus,
    User,
)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class RedisOptimizationTestCase(APITestCase):

    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username="redis_admin",
            password="123",
            user_role="admin",
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.lec_user_1 = User.objects.create_user(
            username="redis_lec1",
            password="123",
            user_role="lecturer",
            is_active=True,
        )
        self.lec_user_2 = User.objects.create_user(
            username="redis_lec2",
            password="123",
            user_role="lecturer",
            is_active=True,
        )
        self.faculty = Faculty.objects.create(name="Khoa CNTT Redis")
        self.lecturer_1 = Lecturer.objects.create(user=self.lec_user_1, faculty=self.faculty)
        self.lecturer_2 = Lecturer.objects.create(user=self.lec_user_2, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        self.subject = Subject.objects.create(code="RDS101", name="Hệ thống phân tán", credit=self.credit)
        self.template = TemplateSyllabus.objects.create(
            name="Mẫu Redis", version="1.0", is_active=True
        )
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Redis",
            subject=self.subject,
            lecturer=self.lecturer_1,
            faculty=self.faculty,
            template=self.template,
            status=Syllabus.Status.APPROVED,
            approved_by=self.admin,
            revision=1,
        )
        self.client.force_authenticate(user=self.admin)


    def test_catalog_cache_hit_and_invalidation_on_attribute_group(self):
        grp = AttributeGroup.objects.create(name="Hình thức Redis")
        AttributeValue.objects.create(attribute_group=grp, name_value="Online")

        res1 = self.client.get("/attribute-groups/")
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res1.data), 1)

        with self.assertNumQueries(0):
            res2 = self.client.get("/attribute-groups/")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data, res1.data)

        add_res = self.client.post(
            f"/attribute-groups/{grp.id}/values/",
            {"name_value": "Offline"},
            format="json",
        )
        self.assertEqual(add_res.status_code, status.HTTP_201_CREATED)

        res3 = self.client.get("/attribute-groups/")
        self.assertEqual(len(res3.data[0]["attribute_values"]), 2)

    @patch("services.cache.cache_service.cache.get", side_effect=ConnectionError("Redis down"))
    @patch("services.cache.cache_service.cache.set", side_effect=ConnectionError("Redis down"))
    def test_catalog_cache_fail_safe_when_redis_down(self, _mock_set, _mock_get):
        result = CatalogCacheService.get_or_set("catalog:test", lambda: ["ok"], timeout=60)
        self.assertEqual(result, ["ok"])


    @patch("services.cache.distributed_lock.get_redis_client")
    def test_distributed_lock_acquire_and_release_with_lua(self, mock_get_client):
        mock_redis = MagicMock()
        mock_redis.set.return_value = True
        mock_get_client.return_value = mock_redis

        with RedisDistributedLock("lock:test_key", timeout=30) as lock:
            self.assertTrue(lock.acquired)
            mock_redis.set.assert_called_once_with("lock:test_key", lock.token, nx=True, ex=30)

        mock_redis.eval.assert_called_once()
        self.assertFalse(lock.acquired)

    @patch("services.cache.distributed_lock.get_redis_client", side_effect=ConnectionError("Redis down"))
    def test_distributed_lock_fail_open_when_redis_down(self, _mock_get_client):
        with RedisDistributedLock("lock:fail_open", timeout=10) as lock:
            self.assertTrue(lock.acquired)

    @patch("services.cache.distributed_lock.get_redis_client")
    def test_clone_template_returns_409_when_locked(self, mock_get_client):
        mock_redis = MagicMock()
        mock_redis.set.return_value = None
        mock_get_client.return_value = mock_redis

        res = self.client.post(f"/templates/{self.template.id}/clone/", {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)

    @patch("services.cache.distributed_lock.get_redis_client")
    def test_approve_syllabus_returns_409_when_locked(self, mock_get_client):
        mock_redis = MagicMock()
        mock_redis.set.return_value = None
        mock_get_client.return_value = mock_redis

        res = self.client.post(f"/syllabuses/{self.syllabus.id}/approve/", {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)


    @patch("syllabuses.views.syllabus_views.ExportSyllabusDocxView._render_docx")
    def test_export_docx_cache_miss_then_hit_and_invalidates_on_revision(self, mock_render):
        mock_render.return_value = io.BytesIO(b"PK-FAKE-DOCX-V1")

        res1 = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1["X-Docx-Cache"], "MISS")
        self.assertEqual(res1.content, b"PK-FAKE-DOCX-V1")
        self.assertEqual(mock_render.call_count, 1)

        res2 = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2["X-Docx-Cache"], "HIT")
        self.assertEqual(res2.content, b"PK-FAKE-DOCX-V1")
        self.assertEqual(mock_render.call_count, 1)

        Syllabus.objects.filter(id=self.syllabus.id).update(revision=2)
        mock_render.return_value = io.BytesIO(b"PK-FAKE-DOCX-V2")
        res3 = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res3["X-Docx-Cache"], "MISS")
        self.assertEqual(res3.content, b"PK-FAKE-DOCX-V2")
        self.assertEqual(mock_render.call_count, 2)

    def test_docx_cache_skips_oversized_payload(self):
        saved = DocxCacheService.set_docx_bytes("docx:big", b"x" * 20, max_bytes=10)
        self.assertFalse(saved)
        self.assertIsNone(DocxCacheService.get_docx_bytes("docx:big"))

    @patch("services.syllabus.pdf_converter_service.PdfConverterService.convert_docx_to_pdf")
    @patch("syllabuses.views.syllabus_views.ExportSyllabusDocxView._render_docx")
    def test_export_pdf_reuses_docx_cache_then_hits_and_invalidates(self, mock_render, mock_convert):
        mock_render.return_value = io.BytesIO(b"PK-FAKE-DOCX-V1")
        mock_convert.return_value = b"%PDF-1.4-V1"

        res_docx = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res_docx.status_code, 200)
        self.assertEqual(mock_render.call_count, 1)

        res_pdf_1 = self.client.get(f"/export-syllabus/{self.syllabus.id}/?file_type=pdf")
        self.assertEqual(res_pdf_1.status_code, 200)
        self.assertEqual(res_pdf_1["Content-Type"], "application/pdf")
        self.assertEqual(res_pdf_1["X-Pdf-Cache"], "MISS")
        self.assertEqual(res_pdf_1.content, b"%PDF-1.4-V1")
        self.assertEqual(mock_render.call_count, 1)
        self.assertEqual(mock_convert.call_count, 1)

        res_pdf_2 = self.client.get(f"/export-syllabus/{self.syllabus.id}/?file_type=pdf")
        self.assertEqual(res_pdf_2.status_code, 200)
        self.assertEqual(res_pdf_2["X-Pdf-Cache"], "HIT")
        self.assertEqual(res_pdf_2.content, b"%PDF-1.4-V1")
        self.assertEqual(mock_convert.call_count, 1)

        Syllabus.objects.filter(id=self.syllabus.id).update(revision=2)
        mock_render.return_value = io.BytesIO(b"PK-FAKE-DOCX-V2")
        mock_convert.return_value = b"%PDF-1.4-V2"
        res_pdf_3 = self.client.get(f"/export-syllabus/{self.syllabus.id}/?file_type=pdf")
        self.assertEqual(res_pdf_3.status_code, 200)
        self.assertEqual(res_pdf_3["X-Pdf-Cache"], "MISS")
        self.assertEqual(res_pdf_3.content, b"%PDF-1.4-V2")
        self.assertEqual(mock_render.call_count, 2)
        self.assertEqual(mock_convert.call_count, 2)

    @patch("services.syllabus.pdf_converter_service.httpx.post")
    @patch("syllabuses.views.syllabus_views.ExportSyllabusDocxView._render_docx")
    def test_export_pdf_returns_503_when_gotenberg_down(self, mock_render, mock_post):
        import httpx
        mock_render.return_value = io.BytesIO(b"PK-FAKE-DOCX")
        mock_post.side_effect = httpx.ConnectError("Connection refused")

        res = self.client.get(f"/export-syllabus/{self.syllabus.id}/?file_type=pdf")
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("không khả dụng", res.data.get("err_msg", ""))

    def test_export_invalid_file_type_returns_400(self):
        res = self.client.get(f"/export-syllabus/{self.syllabus.id}/?file_type=xlsx")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("docx hoặc pdf", res.data.get("err_msg", ""))

    @patch("services.syllabus.pdf_converter_service.httpx.post")
    def test_pdf_converter_validates_input_and_response(self, mock_post):
        from services.syllabus.pdf_converter_service import PdfConversionError, PdfConverterService

        with self.assertRaises(PdfConversionError):
            PdfConverterService.convert_docx_to_pdf(b"")

        bad_resp = MagicMock(status_code=200, content=b"<html>not pdf</html>")
        mock_post.return_value = bad_resp
        with self.assertRaises(PdfConversionError):
            PdfConverterService.convert_docx_to_pdf(b"PK-DOCX")

        good_resp = MagicMock(status_code=200, content=b"%PDF-1.7 valid")
        mock_post.return_value = good_resp
        out = PdfConverterService.convert_docx_to_pdf(b"PK-DOCX")
        self.assertEqual(out, b"%PDF-1.7 valid")


    @patch("services.realtime.notify_service._redis_client")
    def test_assignment_change_notifies_old_and_new_lecturers(self, mock_redis):
        created = NotifyService.notify_syllabus_assignment_changed(
            self.syllabus,
            old_user_id=self.lec_user_1.id,
            new_user_id=self.lec_user_2.id,
        )
        self.assertEqual(len(created), 2)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lec_user_2, message__icontains="phân công"
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lec_user_1, message__icontains="chuyển giao"
            ).exists()
        )
        self.assertEqual(mock_redis.publish.call_count, 2)

    @patch("services.realtime.notify_service._redis_client")
    def test_bulk_update_deadlines_notifies_lecturers(self, mock_redis):
        start_dt = timezone.now()
        end_dt = start_dt + timedelta(days=5)
        res = self.client.patch(
            "/syllabuses/bulk-update-deadlines/",
            {
                "ids": [self.syllabus.id],
                "start_date": start_dt.isoformat(),
                "end_date": end_dt.isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lec_user_1, message__icontains="Thời gian biên soạn"
            ).exists()
        )
        mock_redis.publish.assert_called_once()

    @patch("syllabuses.views.template_views.ShellDocxRenderer")
    def test_preview_template_uses_distinct_hash_files_for_ab_states(self, mock_renderer_cls):
        mock_renderer = MagicMock()
        mock_renderer.render.side_effect = [
            io.BytesIO(b"DOCX-STATE-A"),
            io.BytesIO(b"DOCX-STATE-B"),
        ]
        mock_renderer_cls.return_value = mock_renderer

        res_a1 = self.client.post(
            f"/templates/{self.template.id}/preview/",
            {"block_layout": {"schema_version": "2.1", "marker": "A"}},
            format="json",
        )
        self.assertEqual(res_a1.status_code, 200)
        self.assertEqual(res_a1["X-Docx-Cache"], "MISS")

        res_b = self.client.post(
            f"/templates/{self.template.id}/preview/",
            {"block_layout": {"schema_version": "2.1", "marker": "B"}},
            format="json",
        )
        self.assertEqual(res_b.status_code, 200)
        self.assertEqual(res_b["X-Docx-Cache"], "MISS")

        res_a2 = self.client.post(
            f"/templates/{self.template.id}/preview/",
            {"block_layout": {"schema_version": "2.1", "marker": "A"}},
            format="json",
        )
        self.assertEqual(res_a2.status_code, 200)
        self.assertEqual(res_a2["X-Docx-Cache"], "HIT")
        self.assertEqual(mock_renderer.render.call_count, 2)
        self.assertNotEqual(res_a1.content, res_b.content)
        self.assertEqual(res_a1.content, res_a2.content)

    @patch("handlers.preview_builder.PreviewBuilder.build")
    def test_preview_inline_block_caches_in_redis_by_payload_hash(self, mock_build):
        block = TemplateBlock.objects.create(
            template=self.template,
            code="test_inline_blk",
            name="Mục test inline",
            block_type="text",
            position=1,
            is_active=True,
        )
        mock_build.side_effect = [
            {"elements": [{"type": "paragraph", "text": "A"}]},
            {"elements": [{"type": "paragraph", "text": "B"}]},
        ]
        url = f"/templates/{self.template.id}/blocks/{block.id}/preview-inline/"

        res1 = self.client.post(url, {"style_config": {"content_style": {"font_name": "Arial"}}}, format="json")
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1["X-Preview-Cache"], "MISS")

        res2 = self.client.post(url, {"style_config": {"content_style": {"font_name": "Arial"}}}, format="json")
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2["X-Preview-Cache"], "HIT")
        self.assertEqual(res2.data, res1.data)
        self.assertEqual(mock_build.call_count, 1)

        res3 = self.client.post(url, {"style_config": {"content_style": {"font_name": "Calibri"}}}, format="json")
        self.assertEqual(res3.status_code, 200)
        self.assertEqual(res3["X-Preview-Cache"], "MISS")
        self.assertEqual(mock_build.call_count, 2)

    def test_preview_keys_invalidate_on_custom_column_and_xml_template_changes(self):
        from syllabuses.models import CustomColumn

        block = TemplateBlock.objects.create(
            template=self.template,
            code="sig_blk",
            name="Mục kiểm tra chữ ký",
            block_type="text",
            xml_template="<w:p><w:r><w:t>V1</w:t></w:r></w:p>",
            config={"display_type": "TABLE"},
            position=1,
            is_active=True,
        )
        key_before = DocxCacheService.build_preview_key(self.template, None, {})
        inline_before = DocxCacheService.build_inline_preview_key(
            block, None, [], None, False, None
        )

        col = CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_001",
            column_label="Ghi chú mới",
            position=1,
            is_active=True,
        )
        key_after_col = DocxCacheService.build_preview_key(self.template, None, {})
        self.assertNotEqual(key_before, key_after_col)
        col.delete()

        block.xml_template = "<w:p><w:r><w:t>V2</w:t></w:r></w:p>"
        block.save(update_fields=["xml_template"])
        key_after_xml = DocxCacheService.build_preview_key(self.template, None, {})
        inline_after_xml = DocxCacheService.build_inline_preview_key(
            block, None, [], None, False, None
        )
        self.assertNotEqual(key_before, key_after_xml)
        self.assertNotEqual(inline_before, inline_after_xml)
