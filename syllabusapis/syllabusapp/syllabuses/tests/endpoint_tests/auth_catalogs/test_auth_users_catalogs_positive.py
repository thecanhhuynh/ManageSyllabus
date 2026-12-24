from io import BytesIO
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    AttributeValue,
    Credit,
    Faculty,
    LearningMaterial,
    Lecturer,
    Major,
    ProgrammeLearningOutcome,
    ScheduleGroup,
    Subject,
    Syllabus,
    TemplateSyllabus,
    TrainingProgram,
    TrainingProgramSyllabus,
    TypeLearningMaterial,
    TypeRequirement,
    User,
)


def _build_png_upload(name="sig.png"):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), color="blue").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class AuthUsersCatalogsEndpointPositiveTestCase(TestCase):
    """Endpoint tests positive cho Auth, Users, Signature, Admin Users và Master Catalogs."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Endpoint Pos")
        self.admin = User.objects.create_user(
            username="admin_ep_pos",
            password="Password123!",
            email="admin_ep@ou.edu.vn",
            user_role="admin",
            is_superuser=True,
            is_staff=True,
        )
        self.lecturer_user = User.objects.create_user(
            username="lecturer_ep_pos",
            password="Password123!",
            email="lec_ep@ou.edu.vn",
            first_name="Tran",
            last_name="Minh",
            user_role="lecturer",
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            faculty=self.faculty,
            room="P.101",
        )
        self.client = APIClient()

    def test_register_and_alias_route_return_201_and_hash_password(self):
        for idx, url in enumerate(("/register/", "/api/auth/register/"), start=1):
            res = self.client.post(
                url,
                data={
                    "username": f"new_ep_user_{idx}",
                    "password": "Password123!",
                    "email": f"new_ep_{idx}@ou.edu.vn",
                    "first_name": "Le",
                    "last_name": "Hoa",
                },
                format="json",
            )
            self.assertEqual(res.status_code, 201)
            created = User.objects.get(username=f"new_ep_user_{idx}")
            self.assertTrue(created.check_password("Password123!"))
            self.assertNotIn("password", res.data)

    def test_current_user_get_and_patch_updates_profile(self):
        self.client.force_authenticate(user=self.lecturer_user)
        get_res = self.client.get("/users/current-user/")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.data["username"], "lecturer_ep_pos")

        patch_res = self.client.patch(
            "/users/current-user/",
            data={"first_name": "Nguyen", "last_name": "Binh"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.lecturer_user.refresh_from_db()
        self.assertEqual(self.lecturer_user.first_name, "Nguyen")

    def test_change_password_valid_updates_user_password(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.post(
            "/users/change-password/",
            data={"old_password": "Password123!", "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.lecturer_user.refresh_from_db()
        self.assertTrue(self.lecturer_user.check_password("NewPassword456!"))

    def test_user_signature_post_get_and_delete_flow(self):
        self.client.force_authenticate(user=self.lecturer_user)
        post_res = self.client.post(
            "/users/signature/",
            data={"signature_image": _build_png_upload()},
            format="multipart",
        )
        self.assertIn(post_res.status_code, (200, 201))

        get_res = self.client.get("/users/signature/")
        self.assertEqual(get_res.status_code, 200)
        self.assertTrue(get_res.data.get("signature_url"))

        del_res = self.client.delete("/users/signature/")
        self.assertIn(del_res.status_code, (200, 204))

    def test_admin_users_crud_deactivate_and_activate_flow(self):
        self.client.force_authenticate(user=self.admin)
        list_res = self.client.get("/admin/users/?q=lecturer_ep_pos")
        self.assertEqual(list_res.status_code, 200)

        patch_res = self.client.patch(
            f"/admin/users/{self.lecturer_user.id}/",
            data={"first_name": "AdminUpdated"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)

        del_res = self.client.delete(f"/admin/users/{self.lecturer_user.id}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.lecturer_user.refresh_from_db()
        self.assertFalse(self.lecturer_user.is_active)

        act_res = self.client.post(f"/admin/users/{self.lecturer_user.id}/activate/")
        self.assertEqual(act_res.status_code, 200)
        self.lecturer_user.refresh_from_db()
        self.assertTrue(self.lecturer_user.is_active)

    def test_catalog_read_endpoints_return_200(self):
        credit = Credit.objects.create(
            number_theory=2, number_practice=1, hour_self_study=45
        )
        Subject.objects.create(code="EP101", name="Mon EP 101", credit=credit)
        major = Major.objects.create(
            name="Nganh CNTT EP", code="CNTT_EP", faculty=self.faculty
        )
        TrainingProgram.objects.create(
            name="CTDT 2026", academic_year=2026, major=major
        )
        TypeRequirement.objects.create(name="Tien quyet EP")
        ProgrammeLearningOutcome.objects.create(name="PLO_EP", description="Mo ta PLO")
        LearningMaterial.objects.create(name="Sach EP")
        TypeLearningMaterial.objects.create(name="Giao trinh EP")
        ScheduleGroup.objects.create(name="Ly thuyet EP")

        self.client.force_authenticate(user=self.lecturer_user)
        for url in (
            "/faculties/",
            "/subjects/",
            "/lecturers/",
            "/training-programs/",
            "/type-requirements/",
            "/programme-learning-outcomes/",
            "/learning-materials/",
            "/type-learning-materials/",
            "/schedule-groups/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, f"Failed GET {url}")

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get("/majors/").status_code, 200)

    def test_admin_catalog_write_endpoints_faculty_major_plo(self):
        self.client.force_authenticate(user=self.admin)
        fac_res = self.client.post(
            "/faculties/", data={"name": "Khoa AI EP"}, format="json"
        )
        self.assertEqual(fac_res.status_code, 201)

        maj_res = self.client.post(
            "/majors/",
            data={
                "name": "Nganh AI",
                "code": "AI_EP",
                "faculty": {"id": fac_res.data["id"], "name": fac_res.data["name"]},
            },
            format="json",
        )
        self.assertEqual(maj_res.status_code, 201)

        plo_res = self.client.post(
            "/programme-learning-outcomes/",
            data={"name": "PLO_AI", "description": "Kien thuc AI"},
            format="json",
        )
        self.assertEqual(plo_res.status_code, 201)

    def test_training_program_syllabuses_returns_linked_syllabuses(self):
        credit = Credit.objects.create(
            number_theory=3, number_practice=0, hour_self_study=60
        )
        subject = Subject.objects.create(code="EP201", name="Mon EP 201", credit=credit)
        template = TemplateSyllabus.objects.create(name="Mau EP", version="v1.0")
        syllabus = Syllabus.objects.create(
            name="DC EP 201",
            subject=subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=template,
        )
        major = Major.objects.create(
            name="Nganh KTPM EP", code="KTPM_EP", faculty=self.faculty
        )
        program = TrainingProgram.objects.create(
            name="CTDT KTPM", academic_year=2026, major=major
        )
        TrainingProgramSyllabus.objects.create(
            training_program=program, syllabus=syllabus
        )
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get(f"/training-programs/{program.id}/syllabuses/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["results"]), 1)

    def test_attribute_group_and_values_crud_endpoints(self):
        self.client.force_authenticate(user=self.admin)
        grp_res = self.client.post(
            "/attribute-groups/",
            data={"name": "Nhom Thuoc Tinh EP", "values": ["Gia tri khoi tao"]},
            format="json",
        )
        self.assertEqual(grp_res.status_code, 201)
        grp_id = grp_res.data["id"]

        val_res = self.client.post(
            f"/attribute-groups/{grp_id}/values/",
            data={"name_value": "Gia tri A"},
            format="json",
        )
        self.assertEqual(val_res.status_code, 201)
        val_id = val_res.data["id"]

        patch_res = self.client.patch(
            f"/attribute-groups/{grp_id}/values/{val_id}/",
            data={"name_value": "Gia tri B"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(AttributeValue.objects.get(id=val_id).name_value, "Gia tri B")

        del_res = self.client.delete(f"/attribute-groups/{grp_id}/values/{val_id}/")
        self.assertIn(del_res.status_code, (200, 204))
        self.assertFalse(AttributeValue.objects.filter(id=val_id).exists())
