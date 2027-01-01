from unittest import TestCase
from unittest.mock import patch

from oauth2_provider.contrib.rest_framework import OAuth2Authentication

from services.auth.token_auth_cache import CachedOAuth2Authentication, TokenAuthCacheService
from services.cache.cache_service import CachedCatalogMixin
from services.syllabus.signature_service import SignatureService
from syllabuses.views.academic_views import FacultyView, MajorView
from syllabuses.views.user_views import UserView


class UserAndAdminCacheBypassTest(TestCase):

    def test_user_view_bypasses_cached_oauth2_authentication(self):
        self.assertIn(OAuth2Authentication, UserView.authentication_classes)
        self.assertNotIn(CachedOAuth2Authentication, UserView.authentication_classes)

    def test_admin_major_and_faculty_views_do_not_use_catalog_cache(self):
        self.assertFalse(issubclass(MajorView, CachedCatalogMixin))
        self.assertFalse(issubclass(FacultyView, CachedCatalogMixin))

    def test_resolve_signature_image_reads_db_even_for_hydrated_stub_user(self):
        stub_user = TokenAuthCacheService._hydrate_user(
            {
                "id": 999,
                "username": "stub_lec",
                "is_active": True,
                "lecturer_id": 888,
                "lecturer_faculty_role": "lecturer",
                "lecturer_faculty_id": 1,
                "expires_ts": 9999999999.0,
            }
        )
        self.assertFalse(bool(stub_user.lecturer_profile.signature_image))

        fake_lecturer = type("FakeLec", (), {"signature_image": "signatures/profiles/sig_real.png"})()
        with patch("services.syllabus.signature_service.Lecturer.objects") as mock_mgr:
            mock_mgr.filter.return_value.first.return_value = fake_lecturer
            resolved = SignatureService._resolve_signature_image(stub_user, None)
            mock_mgr.filter.assert_called_once_with(user_id=999)
            self.assertEqual(resolved, "signatures/profiles/sig_real.png")

    def test_save_dean_approval_signature_rejects_invalid_custom_image(self):
        ok, err = SignatureService.save_dean_approval_signature(
            user=object(), syllabus=object(), image_raw="not-a-valid-image"
        )
        self.assertFalse(ok)
        self.assertEqual(err, "Ảnh chữ ký không hợp lệ.")

    def test_save_dean_approval_signature_saves_custom_drawn_png(self):
        import base64
        import io
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGBA", (20, 20), (0, 43, 128, 255)).save(buf, format="PNG")
        b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

        fake_user = type("U", (), {"id": 5, "last_name": "Trưởng", "first_name": "Khoa", "username": "dean"})()
        fake_syllabus = type("S", (), {"faculty": None})()
        fake_sig = type("Sig", (), {"signature_image": type("Img", (), {"name": "dean_sig.png"})()})()

        with (
            patch("services.syllabus.signature_service.Lecturer.objects") as mock_lec_mgr,
            patch("services.syllabus.signature_service.SyllabusSignature.objects") as mock_sig_mgr,
        ):
            mock_lec_mgr.filter.return_value.first.return_value = None
            mock_sig_mgr.filter.return_value.first.return_value = None
            mock_sig_mgr.update_or_create.return_value = (fake_sig, True)

            ok, err = SignatureService.save_dean_approval_signature(
                user=fake_user, syllabus=fake_syllabus, image_raw=b64
            )
            self.assertTrue(ok)
            self.assertEqual(err, "")
            mock_sig_mgr.update_or_create.assert_called_once()
            saved_img = mock_sig_mgr.update_or_create.call_args.kwargs["defaults"]["signature_image"]
            self.assertTrue(saved_img.name.startswith("dean_sig_"))
