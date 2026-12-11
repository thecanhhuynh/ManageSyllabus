from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import Faculty, Major, User


class AdminCrudEndpointNegativeTestCase(TestCase):
    """Endpoint tests negative cho validation & RBAC trên các endpoint CRUD của Admin."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_crud_neg",
            password="Password123!",
            email="admin_crud_neg@ou.edu.vn",
            user_role="admin",
            is_superuser=True,
            is_staff=True,
        )
        self.specialist = User.objects.create_user(
            username="spec_crud_neg",
            password="Password123!",
            email="spec_crud_neg@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer = User.objects.create_user(
            username="lec_crud_neg",
            password="Password123!",
            email="lec_crud_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.faculty = Faculty.objects.create(name="Khoa Existing Neg")
        self.major = Major.objects.create(
            name="Nganh Existing Neg",
            code="EXS01",
            faculty=self.faculty,
        )
        self.client = APIClient()

    def test_faculty_create_duplicate_name_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            "/faculties/",
            data={"name": "khoa existing neg"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_faculty_patch_duplicate_name_returns_400(self):
        other = Faculty.objects.create(name="Khoa Other Neg")
        self.client.force_authenticate(user=self.admin)
        res = self.client.patch(
            f"/faculties/{other.id}/",
            data={"name": "Khoa Existing Neg"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_subject_create_invalid_code_or_zero_credit_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        bad_code_res = self.client.post(
            "/subjects/",
            data={
                "code": "bad code!",
                "name": "Mon Loi Code",
                "credit": {"number_theory": 2, "number_practice": 0, "hour_self_study": 30},
            },
            format="json",
        )
        self.assertEqual(bad_code_res.status_code, 400)

        zero_credit_res = self.client.post(
            "/subjects/",
            data={
                "code": "ZERO01",
                "name": "Mon Zero TC",
                "credit": {"number_theory": 0, "number_practice": 0, "hour_self_study": 30},
            },
            format="json",
        )
        self.assertEqual(zero_credit_res.status_code, 400)

    def test_training_program_out_of_range_academic_year_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            "/training-programs/",
            data={
                "name": "CTDT Year Loi",
                "academic_year": 1995,
                "major": {
                    "id": self.major.id,
                    "name": self.major.name,
                    "code": self.major.code,
                    "faculty": {"id": self.faculty.id, "name": self.faculty.name},
                },
            },
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_specialist_and_lecturer_cannot_write_admin_only_catalogs(self):
        for user in (self.specialist, self.lecturer):
            self.client.force_authenticate(user=user)
            self.assertEqual(
                self.client.post(
                    "/faculties/", data={"name": "Denied"}, format="json"
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    "/subjects/",
                    data={
                        "code": "DEN01",
                        "name": "Denied Sub",
                        "credit": {"number_theory": 2, "number_practice": 0, "hour_self_study": 30},
                    },
                    format="json",
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.get("/majors/").status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    "/programme-learning-outcomes/",
                    data={"name": "PLO_D", "description": "Denied"},
                    format="json",
                ).status_code,
                403,
            )
