"""Unit tests cho CachedOAuth2Authentication và TokenAuthCacheService."""
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from oauth2_provider.models import AccessToken, get_application_model
from rest_framework.test import APIClient

from services.auth.token_auth_cache import TokenAuthCacheService
from syllabuses.models import Faculty, Lecturer, User


class TokenAuthCacheTestCase(TestCase):
    """Kiểm thử Redis cache OAuth2 token, chống truy vấn DB lặp và xử lý token hết hạn."""

    def setUp(self):
        cache.clear()
        self.faculty = Faculty.objects.create(name="Khoa Auth Cache")
        self.user = User.objects.create_user(
            username="auth_cache_lec",
            password="Password123!",
            email="auth_cache@ou.edu.vn",
            user_role="lecturer",
            first_name="Cache",
            last_name="GV",
        )
        Lecturer.objects.create(user=self.user, faculty=self.faculty)

        Application = get_application_model()
        self.app = Application.objects.create(
            name="AuthCacheTestApp",
            client_type=Application.CLIENT_CONFIDENTIAL,
            authorization_grant_type=Application.GRANT_PASSWORD,
        )
        self.valid_token = "valid_cached_oauth_token_001"
        AccessToken.objects.create(
            user=self.user,
            application=self.app,
            token=self.valid_token,
            expires=timezone.now() + timedelta(hours=1),
            scope="read write",
        )
        self.client = APIClient()

    def test_bearer_auth_skips_oauth_db_lookup_on_cache_hit(self):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {self.valid_token}"}

        with CaptureQueriesContext(connection) as miss_ctx:
            res1 = self.client.get("/notifications/", **headers)
        self.assertEqual(res1.status_code, 200)
        self.assertTrue(
            any("oauth2_provider_accesstoken" in q["sql"] for q in miss_ctx)
        )

        with CaptureQueriesContext(connection) as hit_ctx:
            res2 = self.client.get("/notifications/", **headers)
        self.assertEqual(res2.status_code, 200)
        self.assertFalse(
            any("oauth2_provider_accesstoken" in q["sql"] for q in hit_ctx)
        )

    def test_sse_token_resolution_uses_zero_db_queries_on_cache_hit(self):
        user1 = TokenAuthCacheService.resolve_token_user(self.valid_token)
        self.assertIsNotNone(user1)
        self.assertEqual(user1.id, self.user.id)

        with CaptureQueriesContext(connection) as hit_ctx:
            user2 = TokenAuthCacheService.resolve_token_user(self.valid_token)
        self.assertIsNotNone(user2)
        self.assertEqual(user2.id, self.user.id)
        self.assertEqual(len(hit_ctx), 0)

    def test_expired_token_is_rejected_even_if_cached(self):
        expired_tok = "expired_tok_cache_test"
        AccessToken.objects.create(
            user=self.user,
            application=self.app,
            token=expired_tok,
            expires=timezone.now() - timedelta(minutes=5),
            scope="read write",
        )
        self.assertIsNone(TokenAuthCacheService.resolve_token_user(expired_tok))

    def test_cache_failure_falls_back_to_database(self):
        with patch(
            "services.auth.token_auth_cache.cache.get", side_effect=ConnectionError("Redis down")
        ):
            user = TokenAuthCacheService.resolve_token_user(self.valid_token)
        self.assertIsNotNone(user)
        self.assertEqual(user.id, self.user.id)
