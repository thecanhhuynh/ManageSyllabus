"""Unit tests cho chuẩn hóa response `msg` (200/201) và `err_msg` (4xx/5xx)."""
import json

from django.test import SimpleTestCase
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.test import APITestCase

from syllabuses.core.exception_handler import custom_exception_handler, extract_error_message
from syllabuses.models import AttributeGroup, AttributeValue, TemplateSyllabus, User
from syllabuses.core.renderers import StandardMessageRenderer


class StandardMessageUnitTestCase(SimpleTestCase):
    """Kiểm thử cô lập custom_exception_handler và StandardMessageRenderer."""

    def test_extract_error_message_handles_field_dict_and_direct_keys(self):
        self.assertEqual(extract_error_message({"err_msg": "Lỗi trực tiếp"}), "Lỗi trực tiếp")
        self.assertEqual(extract_error_message({"detail": "Not found."}), "Not found.")
        self.assertEqual(
            extract_error_message({"name": ["Trường này bắt buộc."]}),
            "Tên: Trường này bắt buộc.",
        )

    def test_custom_exception_handler_translates_default_drf_errors_to_vietnamese(self):
        auth_resp = custom_exception_handler(exceptions.NotAuthenticated(), {})
        self.assertEqual(auth_resp.data["err_msg"], "Vui lòng đăng nhập để thực hiện thao tác này.")

        throttle_resp = custom_exception_handler(exceptions.Throttled(wait=12.3), {})
        self.assertEqual(throttle_resp.data["err_msg"], "Quá nhiều yêu cầu. Vui lòng thử lại sau 13 giây.")

    def test_custom_exception_handler_normalizes_drf_exceptions_to_err_msg(self):
        for exc, expected_code in [
            (exceptions.NotFound("Không tìm thấy."), 404),
            (exceptions.PermissionDenied("Không có quyền."), 403),
            (exceptions.ValidationError({"code": ["Mã đã tồn tại."]}), 400),
        ]:
            resp = custom_exception_handler(exc, {})
            self.assertIsNotNone(resp)
            self.assertEqual(resp.status_code, expected_code)
            self.assertIn("err_msg", resp.data)
            self.assertNotIn("detail", resp.data)
            self.assertNotIn("error", resp.data)

    def test_standard_message_renderer_normalizes_legacy_keys(self):
        renderer = StandardMessageRenderer()

        ok_resp = Response({"message": "Thành công", "id": 1}, status=200)
        ok_json = json.loads(renderer.render(ok_resp.data, renderer_context={"response": ok_resp}))
        self.assertEqual(ok_json["msg"], "Thành công")
        self.assertEqual(ok_json["id"], 1)
        self.assertNotIn("message", ok_json)

        err_resp = Response({"error": "Thất bại"}, status=400)
        err_json = json.loads(renderer.render(err_resp.data, renderer_context={"response": err_resp}))
        self.assertEqual(err_json["err_msg"], "Thất bại")
        self.assertNotIn("error", err_json)


class StandardMessageApiTestCase(APITestCase):
    """Kiểm thử tích hợp response `msg` / `err_msg` trên API Django thực tế."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="std_msg_admin",
            password="OldPassword123!",
            user_role="admin",
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.client.force_authenticate(user=self.admin)

    def test_error_response_uses_err_msg_and_rest_status_codes(self):
        err_res = self.client.post("/attribute-groups/", {"name": ""}, format="json")
        self.assertEqual(err_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("err_msg", err_res.data)
        self.assertNotIn("error", err_res.data)

        grp = AttributeGroup.objects.create(name="Nhóm chuẩn msg")
        dup_res = self.client.post(
            "/attribute-groups/",
            {"name": "Nhóm chuẩn msg", "values": ["A"]},
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("err_msg", dup_res.data)

        val = AttributeValue.objects.create(attribute_group=grp, name_value="Giá trị 1")
        del_res = self.client.delete(f"/attribute-groups/{grp.id}/values/{val.id}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

        self_del = self.client.delete(f"/admin/users/{self.admin.id}/")
        self.assertEqual(self_del.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("err_msg", self_del.data)

        pw_res = self.client.post(
            "/users/change-password/",
            {"old_password": "OldPassword123!", "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(pw_res.status_code, status.HTTP_200_OK)
        self.assertIn("msg", pw_res.data)
        self.assertNotIn("message", pw_res.data)

    def test_delete_base_template_id_1_is_forbidden(self):
        TemplateSyllabus.objects.get_or_create(
            id=1,
            defaults={"name": "Mẫu gốc chuẩn", "version": "1.0", "is_active": True},
        )
        res = self.client.delete("/templates/1/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("err_msg", res.data)
        self.assertTrue(TemplateSyllabus.objects.filter(id=1).exists())
