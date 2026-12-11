from unittest.mock import patch
import io
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core.files.base import ContentFile
from django.http import JsonResponse
from django.test import RequestFactory, TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from syllabuses.models import (
    Assessment,
    AttributeGroup,
    AttributeValue,
    CourseLearningOutcome,
    CourseObjective,
    Credit,
    Faculty,
    LearningMaterial,
    Lecturer,
    Major,
    ProgrammeLearningOutcome,
    Subject,
    Syllabus,
    SyllabusLearningMaterial,
    TemplateSyllabus,
    TrainingProgram,
    TrainingProgramSyllabus,
    TypeAssessment,
    TypeLearningMaterial,
    User,
)
from syllabuses.views import CustomOauth2TokenView


class AuthAndCurrentUserPositiveTestCase(TestCase):
    """Kiểm thử positive cho CustomOauth2TokenView và UserView.current_user."""

    def setUp(self):
        self.client = APIClient()
        self.factory = RequestFactory()
        self.lecturer_user = User.objects.create_user(
            username="lec_curr_pos",
            password="ValidPassword123!",
            first_name="Minh",
            last_name="Nguyễn",
            email="minh@ou.edu.vn",
            user_role="user",
            is_active=True,
        )

    @patch("syllabuses.views.TokenView.post")
    def test_oauth_token_strips_username_whitespace_on_password_grant(self, mock_super_post):
        mock_super_post.return_value = JsonResponse({"access_token": "tok"}, status=200)
        request = self.factory.post(
            "/o/token/",
            {"grand_type": "password", "username": "  admin01  ", "password": "ValidPassword123!"},
        )

        response = CustomOauth2TokenView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(request.POST["username"], "admin01")
        mock_super_post.assert_called_once()

    @patch("syllabuses.views.TokenView.post")
    def test_oauth_token_non_password_grant_passes_through(self, mock_super_post):
        mock_super_post.return_value = JsonResponse({"access_token": "tok2"}, status=200)
        request = self.factory.post("/o/token/", {"grand_type": "refresh_token"})

        response = CustomOauth2TokenView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        mock_super_post.assert_called_once()

    def test_current_user_get_returns_authenticated_profile(self):
        self.client.force_authenticate(user=self.lecturer_user)
        response = self.client.get("/users/current-user/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "lec_curr_pos")
        self.assertEqual(response.data["first_name"], "Minh")

    def test_current_user_patch_updates_profile_fields(self):
        self.client.force_authenticate(user=self.lecturer_user)
        response = self.client.patch(
            "/users/current-user/",
            {"first_name": "An", "last_name": "Trần"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lecturer_user.refresh_from_db()
        self.assertEqual(self.lecturer_user.first_name, "An")
        self.assertEqual(self.lecturer_user.last_name, "Trần")


class CatalogViewsPositiveTestCase(TestCase):
    """Kiểm thử positive cho Faculty, Subject, Major, TrainingProgram, PLO, Lecturer và AttributeGroup."""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username="admin_cat_pos",
            password="AdminPassword123!",
            email="admin_cat@ou.edu.vn",
            user_role="admin",
        )
        self.specialist = User.objects.create_user(
            username="spec_cat_pos",
            password="SpecPassword123!",
            email="spec_cat@ou.edu.vn",
            user_role="specialist",
            is_active=True,
        )
        self.lecturer_user = User.objects.create_user(
            username="lec_cat_pos",
            password="LecPassword123!",
            first_name="Lan",
            last_name="Lê",
            email="lan@ou.edu.vn",
            user_role="user",
            is_active=True,
        )
        self.inactive_user = User.objects.create_user(
            username="lec_inactive_pos",
            password="LecPassword123!",
            email="inactive@ou.edu.vn",
            user_role="user",
            is_active=False,
        )
        self.faculty = Faculty.objects.create(name="Khoa CNTT")
        self.lecturer = Lecturer.objects.create(user=self.lecturer_user, faculty=self.faculty)
        Lecturer.objects.create(user=self.inactive_user, faculty=self.faculty)
        self.major = Major.objects.create(name="Khoa học máy tính", code="KHMT", faculty=self.faculty)
        self.program = TrainingProgram.objects.create(
            name="CNTT 2025", academic_year=2025, major=self.major
        )

    def test_faculty_crud_by_admin_and_list_by_authenticated(self):
        self.client.force_authenticate(user=self.admin)
        create_res = self.client.post("/faculties/", {"name": "Khoa Ngoại Ngữ"}, format="json")
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        fac_id = create_res.data["id"]

        patch_res = self.client.patch(
            f"/faculties/{fac_id}/", {"name": "Khoa Ngoại Ngữ 2"}, format="json"
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["name"], "Khoa Ngoại Ngữ 2")

        self.client.force_authenticate(user=self.lecturer_user)
        list_res = self.client.get("/faculties/")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(list_res.data["results"]), 2)

        self.client.force_authenticate(user=self.admin)
        del_res = self.client.delete(f"/faculties/{fac_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

    def test_subject_crud_and_search_filter(self):
        self.client.force_authenticate(user=self.admin)
        payload = {
            "name": "Cấu trúc dữ liệu",
            "code": "IT201",
            "credit": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60},
        }
        create_res = self.client.post("/subjects/", payload, format="json")
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        subj_id = create_res.data["id"]

        list_res = self.client.get("/subjects/?q=Cấu trúc")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data["results"]), 1)

        patch_res = self.client.patch(
            f"/subjects/{subj_id}/", {"name": "Cấu trúc dữ liệu và giải thuật"}, format="json"
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)

        del_res = self.client.delete(f"/subjects/{subj_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

    def test_major_create_and_update_by_admin(self):
        self.client.force_authenticate(user=self.admin)
        create_res = self.client.post(
            "/majors/",
            {
                "name": "Hệ thống thông tin",
                "code": "HTTT",
                "faculty": {"id": self.faculty.id, "name": self.faculty.name},
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        major_id = create_res.data["id"]

        update_res = self.client.patch(
            f"/majors/{major_id}/",
            {"name": "Hệ thống thông tin quản lý"},
            format="json",
        )
        self.assertEqual(update_res.status_code, status.HTTP_200_OK)
        self.assertEqual(update_res.data["name"], "Hệ thống thông tin quản lý")

    def test_training_program_get_syllabuses_returns_linked_items(self):
        credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=45)
        subject = Subject.objects.create(name="Python", code="PY101", credit=credit)
        template = TemplateSyllabus.objects.create(name="T1", version="v1.0", is_active=True)
        syllabus = Syllabus.objects.create(
            name="Đề cương Python",
            subject=subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=template,
        )
        TrainingProgramSyllabus.objects.create(training_program=self.program, syllabus=syllabus)

        self.client.force_authenticate(user=self.admin)
        res = self.client.get(f"/training-programs/{self.program.id}/syllabuses/")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data["results"] if isinstance(res.data, dict) else res.data
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], syllabus.id)

    def test_plo_crud_and_length_ordering(self):
        self.client.force_authenticate(user=self.admin)
        self.client.post(
            "/programme-learning-outcomes/",
            {"name": "PLO10", "description": "Mô tả 10"},
            format="json",
        )
        self.client.post(
            "/programme-learning-outcomes/",
            {"name": "PLO2", "description": "Mô tả 2"},
            format="json",
        )

        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get("/programme-learning-outcomes/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [item["name"] for item in res.data["results"]]
        self.assertEqual(names, ["PLO2", "PLO10"])

    def test_lecturer_list_excludes_inactive_users(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get("/lecturers/")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(self.lecturer_user.id, ids)
        self.assertNotIn(self.inactive_user.id, ids)

    def test_attribute_group_create_add_and_manage_value(self):
        self.client.force_authenticate(user=self.specialist)
        create_res = self.client.post(
            "/attribute-groups/",
            {"name": "Hình thức học", "values": ["Trực tiếp"]},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        group_id = create_res.data["id"]

        add_res = self.client.post(
            f"/attribute-groups/{group_id}/values/",
            {"name_value": "Trực tuyến"},
            format="json",
        )
        self.assertEqual(add_res.status_code, status.HTTP_201_CREATED)
        val_id = add_res.data["id"]

        patch_res = self.client.patch(
            f"/attribute-groups/{group_id}/values/{val_id}/",
            {"name_value": "Kết hợp"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["name_value"], "Kết hợp")

        del_res = self.client.delete(f"/attribute-groups/{group_id}/values/{val_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(AttributeValue.objects.filter(id=val_id).exists())


class SyllabusDetailActionsAndExportPositiveTestCase(TestCase):
    """Kiểm thử positive cho SyllabusView actions, control-fields và ExportSyllabusDocxView fallback."""

    def setUp(self):
        self.client = APIClient()
        self.specialist = User.objects.create_user(
            username="spec_syl_pos",
            password="SpecPassword123!",
            user_role="specialist",
            is_active=True,
        )
        self.lecturer_user = User.objects.create_user(
            username="lec_syl_pos",
            password="LecPassword123!",
            first_name="Bình",
            last_name="Phạm",
            user_role="user",
            is_active=True,
        )
        self.faculty = Faculty.objects.create(name="Khoa CNTT")
        self.lecturer = Lecturer.objects.create(user=self.lecturer_user, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=60)
        self.subject = Subject.objects.create(name="Lập trình Web", code="WEB201", credit=self.credit)
        self.template = TemplateSyllabus.objects.create(name="T2025", version="v1.0", is_active=True)
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Web",
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=self.template,
            status=Syllabus.Status.DRAFT,
        )

    def test_syllabus_update_allowed_when_not_approved(self):
        self.client.force_authenticate(user=self.lecturer_user)
        now = timezone.now()
        res = self.client.patch(
            f"/syllabuses/{self.syllabus.id}/",
            {
                "name": "Đề cương Web Cập nhật",
                "start_date_edition": now.isoformat(),
                "end_date_edition": (now + timedelta(days=5)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.name, "Đề cương Web Cập nhật")
        self.assertIn("Phạm Bình đã chỉnh sửa", self.syllabus.edit_date)

    def test_syllabus_get_clos_assessments_and_materials(self):
        co = CourseObjective.objects.create(syllabus=self.syllabus, content="Hiểu Web", position=1)
        CourseLearningOutcome.objects.create(course_objective=co, content="Viết API", position=1)
        t_ass = TypeAssessment.objects.create(name="Giữa kỳ")
        Assessment.objects.create(syllabus=self.syllabus, type_assessment=t_ass)
        t_mat = TypeLearningMaterial.objects.create(name="Giáo trình")
        mat = LearningMaterial.objects.create(name="Django in Action")
        SyllabusLearningMaterial.objects.create(
            syllabus=self.syllabus, learning_material=mat, type_material=t_mat
        )

        self.client.force_authenticate(user=self.lecturer_user)
        clos_res = self.client.get(f"/syllabuses/{self.syllabus.id}/clos/")
        self.assertEqual(clos_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(clos_res.data), 1)
        self.assertEqual(clos_res.data[0]["name"], "CLO1.1")

        ass_res = self.client.get(f"/syllabuses/{self.syllabus.id}/assessments/")
        self.assertEqual(ass_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ass_res.data[0]["name"], "Giữa kỳ")

        mat_res = self.client.get(f"/syllabuses/{self.syllabus.id}/learning-materials/")
        self.assertEqual(mat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(mat_res.data[0]["name"], "Django in Action")

    @patch("syllabuses.views.MasterTemplateRenderer.get_all_available_tags")
    def test_template_control_fields_returns_tags_for_specialist(self, mock_tags):
        mock_tags.return_value = [{"tag": "SUBJECT_NAME", "label": "Tên môn học"}]
        self.client.force_authenticate(user=self.specialist)

        res = self.client.get(f"/templates/{self.template.id}/control-fields/")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data[0]["tag"], "SUBJECT_NAME")

    @patch("syllabuses.views.BlockStyleDocxRenderer")
    def test_export_syllabus_falls_back_to_block_style_renderer_when_no_blocks(self, mock_renderer_cls):
        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = self.specialist
        self.syllabus.save(update_fields=["status", "approved_by"])
        self.template.file_clean.save("clean.docx", ContentFile(b"PK\x03\x04fake"), save=True)
        mock_instance = MagicMock()
        mock_instance.render.return_value = io.BytesIO(b"PK\x03\x04rendered")
        mock_renderer_cls.return_value = mock_instance

        res = self.client.get(f"/export-syllabus/{self.syllabus.id}/")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mock_instance.render.assert_called_once()
        self.template.file_clean.delete(save=False)

    @patch("syllabuses.views.SyllabusDocxRenderer")
    def test_export_syllabus_falls_back_to_v1_renderer_when_no_template_file(self, mock_v1_cls):
        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = self.specialist
        self.syllabus.save(update_fields=["status", "approved_by"])
        mock_instance = MagicMock()
        mock_instance.render.return_value = io.BytesIO(b"PK\x03\x04v1docx")
        mock_v1_cls.return_value = mock_instance

        res = self.client.get(f"/export-syllabus/{self.syllabus.id}/")

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mock_instance.render.assert_called_once()


class CatalogsViewsExtendedPositiveTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.factory = RequestFactory()
        self.admin = User.objects.create_user(
            username="adm_cmp", password="StrongPassword123!", user_role="admin", is_staff=True
        )
        self.specialist = User.objects.create_user(
            username="spec_cmp", password="StrongPassword123!", user_role="specialist"
        )
        self.lecturer_user = User.objects.create_user(
            username="lec_cmp", password="StrongPassword123!", user_role="user"
        )
        self.other_user = User.objects.create_user(
            username="lec_other_cmp", password="StrongPassword123!", user_role="user"
        )
        self.faculty = Faculty.objects.create(name="Khoa CNTT Complete")
        self.faculty_b = Faculty.objects.create(name="Khoa KT Complete")
        self.lecturer = Lecturer.objects.create(user=self.lecturer_user, faculty=self.faculty)
        self.other_lecturer = Lecturer.objects.create(user=self.other_user, faculty=self.faculty_b)
        self.credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=60)
        self.subject = Subject.objects.create(name="Kỹ thuật phần mềm", code="SE201", credit=self.credit)
        self.major = Major.objects.create(name="CNTT Complete", faculty=self.faculty)
        self.tp = TrainingProgram.objects.create(name="K2025 Complete", major=self.major, academic_year=2025)
        self.tpl = TemplateSyllabus.objects.create(name="Tpl Complete", version="1.0", is_active=True)
        self.syllabus = Syllabus.objects.create(
            name="SE201 Syllabus",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.tpl,
            status="Draft",
        )

    @patch("syllabuses.views.TokenView.post")
    def test_oauth_refresh_token_bypasses_password_check(self, mock_super):
        mock_super.return_value = JsonResponse({"access_token": "refreshed"}, status=200)
        req = self.factory.post("/o/token/", {"grand_type": "refresh_token", "refresh_token": "abc"})
        res = CustomOauth2TokenView.as_view()(req)
        self.assertEqual(res.status_code, 200)
        mock_super.assert_called_once()

    def test_current_user_get_returns_profile(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get("/users/current-user/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["username"], "lec_cmp")

    def test_current_user_patch_updates_name(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.patch("/users/current-user/", {"first_name": "An", "last_name": "Nguyễn"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.lecturer_user.refresh_from_db()
        self.assertEqual(self.lecturer_user.first_name, "An")

    def test_faculty_list_authenticated(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get("/faculties/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_subject_search_filter(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get("/subjects/?search=SE201")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_major_patch_updates_name(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.patch(f"/majors/{self.major.id}/", {"name": "CNTT Updated"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_plo_filter_by_training_program_id(self):
        ProgrammeLearningOutcome.objects.create(name="PLO1", description="Chuẩn đầu ra 1")
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.get(f"/programme-learning-outcomes/?training_program_id={self.tp.id}")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_lecturer_post_method_not_allowed(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post("/lecturers/", {})
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

