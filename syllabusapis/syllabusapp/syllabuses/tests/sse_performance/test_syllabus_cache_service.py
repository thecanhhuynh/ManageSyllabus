"""Unit tests cho SyllabusCacheService và caching GET /syllabuses/<id>/."""
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from services.cache.syllabus_cache_service import SyllabusCacheService
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    Subject,
    Syllabus,
    TemplateSyllabus,
    TextSubSection,
    User,
)


class SyllabusCacheServiceTestCase(TestCase):
    """Kiểm thử cache hit/miss, RBAC isolation, O(1) invalidation và fail-safe Redis."""

    def setUp(self):
        cache.clear()
        self.faculty = Faculty.objects.create(name="Khoa Cache Test")
        self.owner_user = User.objects.create_user(
            username="owner_cache_lec",
            password="Password123!",
            email="owner_cache@ou.edu.vn",
            user_role="lecturer",
        )
        self.other_user = User.objects.create_user(
            username="other_cache_lec",
            password="Password123!",
            email="other_cache@ou.edu.vn",
            user_role="lecturer",
        )
        self.specialist = User.objects.create_user(
            username="spec_cache_user",
            password="Password123!",
            email="spec_cache@ou.edu.vn",
            user_role="specialist",
        )
        self.owner_lec = Lecturer.objects.create(user=self.owner_user, faculty=self.faculty)
        Lecturer.objects.create(user=self.other_user, faculty=self.faculty)

        credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        subject = Subject.objects.create(code="CACHE101", name="Mon Cache", credit=credit)
        self.template = TemplateSyllabus.objects.create(
            name="Template Cache",
            version="v1.0",
            is_active=True,
            block_layout={"label_overrides": {"credit": {"credit_total": "TC Cu"}}},
        )
        self.syllabus = Syllabus.objects.create(
            name="De cuong Cache",
            subject=subject,
            lecturer=self.owner_lec,
            faculty=self.faculty,
            template=self.template,
            status="Draft",
        )
        main = MainSection.objects.create(
            syllabus=self.syllabus, code="M1", name="Muc 1", position=1
        )
        TextSubSection.objects.create(
            main_section=main, code="S1", name="Tieu muc 1", type="text", position=1, content="Noi dung cu"
        )
        self.client = APIClient()

    def test_retrieve_uses_cache_on_second_call_and_enforces_rbac(self):
        self.client.force_authenticate(user=self.owner_user)
        with CaptureQueriesContext(connection) as miss_ctx:
            res_miss = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res_miss.status_code, 200)
        self.assertGreater(len(miss_ctx), 5)

        with CaptureQueriesContext(connection) as hit_ctx:
            res_hit = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res_hit.status_code, 200)
        self.assertLessEqual(len(hit_ctx), 2)
        self.assertEqual(res_hit.data["name"], "De cuong Cache")

        # User khác vẫn bị chặn 404 dù cache đã nạp bởi chủ sở hữu
        self.client.force_authenticate(user=self.other_user)
        res_other = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res_other.status_code, 404)

    def test_template_style_update_invalidates_syllabus_cache_in_o1(self):
        self.client.force_authenticate(user=self.owner_user)
        res1 = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res1.data["label_overrides"]["credit"]["credit_total"], "TC Cu")

        self.client.force_authenticate(user=self.specialist)
        patch_res = self.client.patch(
            f"/templates/{self.template.id}/style-config/",
            data={"block_layout": {"label_overrides": {"credit": {"credit_total": "TC Moi"}}}},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)

        self.client.force_authenticate(user=self.owner_user)
        res2 = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.data["label_overrides"]["credit"]["credit_total"], "TC Moi")

    def test_cache_service_is_fail_safe_when_redis_unavailable(self):
        with patch("services.cache.syllabus_cache_service.cache.get", side_effect=ConnectionError("Redis down")):
            self.assertIsNone(SyllabusCacheService.get_detail(1, 1, 1))
        with patch("services.cache.syllabus_cache_service.cache.set", side_effect=ConnectionError("Redis down")):
            self.assertFalse(SyllabusCacheService.set_detail(1, 1, 1, {"id": 1}))
