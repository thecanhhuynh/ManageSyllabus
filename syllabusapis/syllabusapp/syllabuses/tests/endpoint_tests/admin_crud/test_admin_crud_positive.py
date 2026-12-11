from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    AttributeGroup,
    Faculty,
    Major,
    ProgrammeLearningOutcome,
    Subject,
    TrainingProgram,
    User,
)


class AdminCrudEndpointPositiveTestCase(TestCase):
    """Endpoint tests positive cho vòng đời CRUD đầy đủ của role Admin trên 7 resource."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_crud_pos",
            password="Password123!",
            email="admin_crud@ou.edu.vn",
            user_role="admin",
            is_superuser=True,
            is_staff=True,
        )
        self.faculty = Faculty.objects.create(name="Khoa Seed Admin")
        self.major = Major.objects.create(
            name="Nganh Seed Admin",
            code="SEED01",
            faculty=self.faculty,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def test_admin_user_full_crud_and_activate_lifecycle(self):
        create_res = self.client.post(
            "/admin/users/",
            data={
                "username": "created_by_admin",
                "password": "Password123!",
                "email": "created_admin@ou.edu.vn",
                "first_name": "Pham",
                "last_name": "Dung",
                "user_role": "specialist",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        uid = create_res.data["id"]

        self.assertEqual(self.client.get(f"/admin/users/{uid}/").status_code, 200)
        self.assertEqual(
            self.client.patch(
                f"/admin/users/{uid}/",
                data={"first_name": "Updated"},
                format="json",
            ).status_code,
            200,
        )
        self.assertIn(
            self.client.delete(f"/admin/users/{uid}/").status_code, (200, 204)
        )
        self.assertFalse(User.objects.get(id=uid).is_active)
        self.assertEqual(
            self.client.post(f"/admin/users/{uid}/activate/").status_code, 200
        )
        self.assertTrue(User.objects.get(id=uid).is_active)

    def test_admin_faculty_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/faculties/", data={"name": "Khoa Kinh Te CRUD"}, format="json"
        )
        self.assertEqual(create_res.status_code, 201)
        fid = create_res.data["id"]

        self.assertEqual(self.client.get("/faculties/").status_code, 200)
        patch_res = self.client.patch(
            f"/faculties/{fid}/",
            data={"name": "Khoa Kinh Te Moi"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(Faculty.objects.get(id=fid).name, "Khoa Kinh Te Moi")

        del_res = self.client.delete(f"/faculties/{fid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(Faculty.objects.filter(id=fid).exists())

    def test_admin_subject_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/subjects/",
            data={
                "code": "CRUD101",
                "name": "Mon CRUD 101",
                "credit": {
                    "number_theory": 2,
                    "number_practice": 1,
                    "hour_self_study": 60,
                },
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        sid = create_res.data["id"]

        self.assertEqual(self.client.get("/subjects/?q=CRUD101").status_code, 200)
        patch_res = self.client.patch(
            f"/subjects/{sid}/",
            data={"name": "Mon CRUD 101 Updated"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(Subject.objects.get(id=sid).name, "Mon CRUD 101 Updated")

        del_res = self.client.delete(f"/subjects/{sid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(Subject.objects.filter(id=sid).exists())

    def test_admin_major_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/majors/",
            data={
                "name": "Nganh CRUD",
                "code": "MJR99",
                "faculty": {"id": self.faculty.id, "name": self.faculty.name},
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        mid = create_res.data["id"]

        self.assertEqual(self.client.get("/majors/").status_code, 200)
        patch_res = self.client.patch(
            f"/majors/{mid}/",
            data={"name": "Nganh CRUD Updated"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(Major.objects.get(id=mid).name, "Nganh CRUD Updated")

        del_res = self.client.delete(f"/majors/{mid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(Major.objects.filter(id=mid).exists())

    def test_admin_training_program_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/training-programs/",
            data={
                "name": "CTDT CRUD 2026",
                "academic_year": 2026,
                "major": {
                    "id": self.major.id,
                    "name": self.major.name,
                    "code": self.major.code,
                    "faculty": {"id": self.faculty.id, "name": self.faculty.name},
                },
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        tpid = create_res.data["id"]

        self.assertEqual(self.client.get("/training-programs/").status_code, 200)
        patch_res = self.client.patch(
            f"/training-programs/{tpid}/",
            data={"name": "CTDT CRUD 2027", "academic_year": 2027},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(TrainingProgram.objects.get(id=tpid).academic_year, 2027)

        del_res = self.client.delete(f"/training-programs/{tpid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(TrainingProgram.objects.filter(id=tpid).exists())

    def test_admin_plo_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/programme-learning-outcomes/",
            data={"name": "PLO_CRUD", "description": "Mo ta ban dau"},
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        pid = create_res.data["id"]

        self.assertEqual(
            self.client.get("/programme-learning-outcomes/").status_code, 200
        )
        patch_res = self.client.patch(
            f"/programme-learning-outcomes/{pid}/",
            data={"description": "Mo ta cap nhat"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(
            ProgrammeLearningOutcome.objects.get(id=pid).description,
            "Mo ta cap nhat",
        )

        del_res = self.client.delete(f"/programme-learning-outcomes/{pid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(ProgrammeLearningOutcome.objects.filter(id=pid).exists())

    def test_admin_attribute_group_full_crud_lifecycle(self):
        create_res = self.client.post(
            "/attribute-groups/",
            data={"name": "Nhom CRUD", "values": ["A", "B"]},
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        gid = create_res.data["id"]

        self.assertEqual(self.client.get(f"/attribute-groups/{gid}/").status_code, 200)
        patch_res = self.client.patch(
            f"/attribute-groups/{gid}/",
            data={"name": "Nhom CRUD Updated"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(AttributeGroup.objects.get(id=gid).name, "Nhom CRUD Updated")

        del_res = self.client.delete(f"/attribute-groups/{gid}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(AttributeGroup.objects.filter(id=gid).exists())
