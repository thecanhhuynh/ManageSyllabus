"""Xác thực OAuth2 có Redis cache (TTL <= 60s) để giảm tải MySQL khi tải đồng thời cao."""
import hashlib
import logging
import time

from django.core.cache import cache
from oauth2_provider.contrib.rest_framework import OAuth2Authentication

logger = logging.getLogger(__name__)

DEFAULT_TOKEN_CACHE_TTL = 60


class TokenAuthCacheService:
    """Cache kết quả xác thực OAuth2 AccessToken trên Redis DB 1 (fail-safe)."""

    @staticmethod
    def _build_key(raw_token: str) -> str:
        digest = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()[:32]
        return f"oauth:tok:{digest}"

    @classmethod
    def get_authenticated_user(cls, raw_token: str):
        """Đọc User đã xác thực từ Redis (0 câu SQL MySQL khi hit, tự từ chối nếu hết hạn)."""
        if not raw_token:
            return None
        try:
            cached = cache.get(cls._build_key(raw_token))
        except Exception as err:
            logger.warning("TokenAuthCacheService get failed: %s", err)
            return None

        if not isinstance(cached, dict):
            return None
        if not cached.get("is_active"):
            return None
        if float(cached.get("expires_ts") or 0) <= time.time():
            return None
        return cls._hydrate_user(cached)

    @classmethod
    def set_authenticated_user(cls, raw_token: str, user, expires_dt) -> None:
        """Lưu thông tin rút gọn của User + Lecturer lên Redis với TTL ngắn."""
        if not raw_token or not user or not user.is_active or not expires_dt:
            return
        remaining = int(expires_dt.timestamp() - time.time())
        if remaining <= 1:
            return
        ttl = min(DEFAULT_TOKEN_CACHE_TTL, remaining)
        payload = cls._serialize_user(user, expires_dt.timestamp())
        try:
            cache.set(cls._build_key(raw_token), payload, timeout=ttl)
        except Exception as err:
            logger.warning("TokenAuthCacheService set failed: %s", err)

    @classmethod
    def resolve_token_user(cls, raw_token: str):
        """Xác thực raw OAuth2 token: ưu tiên Redis cache, fallback MySQL nếu miss."""
        if not raw_token:
            return None
        cached_user = cls.get_authenticated_user(raw_token)
        if cached_user is not None:
            return cached_user

        from oauth2_provider.models import AccessToken

        access_token = (
            AccessToken.objects.select_related("user", "user__lecturer_profile")
            .filter(token=raw_token)
            .first()
        )
        if not access_token or not access_token.is_valid():
            return None
        user = access_token.user
        if not user or not user.is_active:
            return None

        cls.set_authenticated_user(raw_token, user, access_token.expires)
        return user

    @staticmethod
    def _serialize_user(user, expires_ts: float) -> dict:
        """Chuyển User + lecturer_profile sang dict nhẹ để lưu Redis."""
        lecturer = getattr(user, "lecturer_profile", None)
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
            "user_role": getattr(user, "user_role", "user"),
            "is_active": bool(user.is_active),
            "is_staff": bool(user.is_staff),
            "is_superuser": bool(user.is_superuser),
            "lecturer_id": lecturer.id if lecturer else None,
            "lecturer_faculty_role": getattr(lecturer, "faculty_role", None) if lecturer else None,
            "lecturer_faculty_id": lecturer.faculty_id if lecturer else None,
            "expires_ts": float(expires_ts),
        }

    @staticmethod
    def _hydrate_user(data: dict):
        """Tái tạo object User & Lecturer trong bộ nhớ không cần truy vấn DB."""
        from syllabuses.models import Lecturer, User

        user = User(
            id=data["id"],
            username=data["username"],
            email=data.get("email", ""),
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
            user_role=data.get("user_role", "user"),
            is_active=True,
            is_staff=bool(data.get("is_staff", False)),
            is_superuser=bool(data.get("is_superuser", False)),
        )
        user._state.adding = False
        user._state.db = "default"

        lec_id = data.get("lecturer_id")
        if lec_id is not None:
            lecturer = Lecturer(
                id=lec_id,
                user_id=user.id,
                faculty_role=data.get("lecturer_faculty_role"),
                faculty_id=data.get("lecturer_faculty_id"),
            )
            lecturer._state.adding = False
            lecturer._state.db = "default"
            user._state.fields_cache["lecturer_profile"] = lecturer
        return user


class CachedOAuth2Authentication(OAuth2Authentication):
    """DRF OAuth2Authentication có Redis cache chống nghẽn MySQL khi tải đồng thời cao."""

    def authenticate(self, request):
        raw_token = self._extract_bearer_token(request)
        if not raw_token:
            return None

        cached_user = TokenAuthCacheService.get_authenticated_user(raw_token)
        if cached_user is not None:
            return (cached_user, None)

        auth_result = super().authenticate(request)
        if not auth_result:
            return None

        user, token_obj = auth_result
        if user and user.is_active and token_obj is not None:
            TokenAuthCacheService.set_authenticated_user(
                raw_token, user, getattr(token_obj, "expires", None)
            )
        return auth_result

    @staticmethod
    def _extract_bearer_token(request) -> str:
        """Trích xuất chuỗi token từ header Authorization: Bearer <token>."""
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            return ""
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return ""
        return parts[1].strip()
