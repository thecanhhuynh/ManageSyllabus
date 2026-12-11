from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import Faculty, Major, User


class AuthUsersCatalogsEndpointNegativeTestCase(TestCase):
    """Endpoint tests negative cho OAuth2, Register, Signature, RBAC và Catalogs."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa EP Neg")
        self.admin = User.objects.create_user(
            username="admin_ep_neg",
            password="Password123!",
            email="admin_ep_neg@ou.edu.vn",
            user_role="admin",
            is_superuser=True,
            is_staff=True,
        )
        self.lecturer = User.objects.create_user(
            username="lecturer_ep_neg",
            password="Password123!",
            email="lec_ep_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.specialist = User.objects.create_user(
            username="specialist_ep_neg",
            password="Password123!",
            email="spec_ep_neg@ou.edu.vn",
            user_role="specialist",
        )
        self.client = APIClient()

    def test_oauth_token_blank_username_returns_400(self):
        res = self.client.post(
            "/o/token/",
            data={"grand_type": "password", "username": "   ", "password": "Password123!"},
        )
        self.assertEqual(res.status_code, 400)

    def test_oauth_token_short_username_returns_400(self):
        res = self.client.post(
            "/o/token/",
            data={"grand_type": "password", "username": "ab", "password": "Password123!"},
        )
        self.assertEqual(res.status_code, 400)

    def test_oauth_token_empty_password_returns_400(self):
        res = self.client.post(
            "/o/token/",
            data={"grand_type": "password", "username": "valid_user", "password": ""},
        )
        self.assertEqual(res.status_code, 400)

    def test_register_duplicate_username_returns_409(self):
        res = self.client.post(
            "/register/",
            data={
                "username": "lecturer_ep_neg",
                "password": "Password123!",
                "email": "other@ou.edu.vn",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 409)

    def test_current_user_without_token_returns_401(self):
        self.assertEqual(self.client.get("/users/current-user/").status_code, 401)

    def test_change_password_wrong_old_password_returns_400(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post(
            "/users/change-password/",
            data={"old_password": "WrongPassword!", "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_upload_invalid_signature_file_returns_400(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post(
            "/users/signature/",
            data={"signature_image": "invalid-base64-data"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_lecturer_access_admin_users_returns_403(self):
        self.client.force_authenticate(user=self.lecturer)
        self.assertEqual(self.client.get("/admin/users/").status_code, 403)

    def test_specialist_activate_user_returns_403(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.post(f"/admin/users/{self.lecturer.id}/activate/")
        self.assertEqual(res.status_code, 403)

    def test_post_to_readonly_lecturers_endpoint_returns_405(self):
        self.client.force_authenticate(user=self.lecturer)
        res = self.client.post("/lecturers/", data={}, format="json")
        self.assertEqual(res.status_code, 405)

    def test_create_duplicate_faculty_and_major_code_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        Major.objects.create(name="Nganh Dup", code="DUP01", faculty=self.faculty)
        maj_res = self.client.post(
            "/majors/",
            data={"name": "Nganh Khac", "code": "DUP01", "faculty_id": self.faculty.id},
            format="json",
        )
        self.assertEqual(maj_res.status_code, 400)

    def test_lecturer_write_catalog_endpoints_return_403(self):
        self.client.force_authenticate(user=self.lecturer)
        self.assertEqual(
            self.client.post("/faculties/", data={"name": "Hack"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/attribute-groups/", data={"name": "Hack"}, format="json").status_code,
            403,
        )
