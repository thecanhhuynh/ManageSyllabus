from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    ReferenceSubSection,
    ScheduleGroup,
    Subject,
    Syllabus,
    TemplateSyllabus,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
    User,
)


class SyllabusLifecycleEndpointNegativeTestCase(TestCase):

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Syl EP Neg")
        self.other_faculty = Faculty.objects.create(name="Khoa Khac EP Neg")
        self.lecturer_a = User.objects.create_user(
            username="lec_a_syl_neg",
            password="Password123!",
            email="leca_syl@ou.edu.vn",
            user_role="lecturer",
        )
        self.lec_profile_a = Lecturer.objects.create(
            user=self.lecturer_a,
            faculty=self.faculty,
            faculty_role=Lecturer.FacultyRole.LECTURER,
        )
        self.other_leader = User.objects.create_user(
            username="leader_other_fac",
            password="Password123!",
            email="leader_other@ou.edu.vn",
            user_role="lecturer",
        )
        Lecturer.objects.create(
            user=self.other_leader,
            faculty=self.other_faculty,
            faculty_role=Lecturer.FacultyRole.DEAN,
        )
        self.credit = Credit.objects.create(
            number_theory=2, number_practice=1, hour_self_study=60
        )
        self.subject = Subject.objects.create(
            code="SYL201", name="Mon Syl 201", credit=self.credit
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Syl Neg", version="v1.0", is_active=True
        )
        self.syllabus = Syllabus.objects.create(
            name="DC Syl 201",
            subject=self.subject,
            lecturer=self.lec_profile_a,
            faculty=self.faculty,
            template=self.template,
            status="Draft",
            revision=3,
        )
        self.main_sec = MainSection.objects.create(
            syllabus=self.syllabus, name="Muc 1", code="M1", position=1
        )
        self.client = APIClient()

    def _patch_reference_as_lecturer(self, code, ref_data):
        ref_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec,
            name=code,
            code=code,
            type="reference",
            position=1,
        )
        self.client.force_authenticate(user=self.lecturer_a)
        return self.client.patch(
            f"/syllabuses/{self.syllabus.id}/",
            data={
                "revision": self.syllabus.revision,
                "main_sections": [
                    {
                        "id": self.main_sec.id,
                        "sub_sections": [{"id": ref_sub.id, "reference_data": ref_data}],
                    }
                ],
            },
            format="json",
        )

    def test_retrieve_nonexistent_syllabus_returns_404(self):
        self.client.force_authenticate(user=self.lecturer_a)
        self.assertEqual(self.client.get("/syllabuses/999999/").status_code, 404)

    def test_patch_with_stale_revision_returns_400(self):
        self.client.force_authenticate(user=self.lecturer_a)
        res = self.client.patch(
            f"/syllabuses/{self.syllabus.id}/",
            data={"revision": 1, "main_sections": []},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_patch_requirement_subject_self_reference_returns_400(self):
        type_req = TypeRequirement.objects.create(name="Tien quyet Neg")
        res = self._patch_reference_as_lecturer(
            "requirement_subject",
            [{"subject_id": self.subject.id, "requirement_type": {"id": type_req.id}}],
        )
        self.assertEqual(res.status_code, 400)

    def test_patch_learning_material_duplicate_name_returns_400(self):
        type_mat = TypeLearningMaterial.objects.create(name="Tham khao Neg")
        res = self._patch_reference_as_lecturer(
            "learning_material",
            [
                {"name": "Book X", "type_material": {"id": type_mat.id}},
                {"name": "book x", "type_material": {"id": type_mat.id}},
            ],
        )
        self.assertEqual(res.status_code, 400)

    def test_patch_assessment_weight_not_100_returns_400(self):
        type_ass = TypeAssessment.objects.create(name="Giua ky Neg")
        res = self._patch_reference_as_lecturer(
            "assessment_method",
            [{"type_assessment": {"id": type_ass.id}, "assessment_methods": [{"name": "A", "weight": 80}]}],
        )
        self.assertEqual(res.status_code, 400)

    def test_patch_teaching_sessions_duplicate_session_no_returns_400(self):
        grp = ScheduleGroup.objects.create(name="LT Neg")
        res = self._patch_reference_as_lecturer(
            "teaching_sessions",
            [
                {
                    "schedule_group": {"id": grp.id},
                    "teaching_sessions": [
                        {"session_no": 1, "content": "A"},
                        {"session_no": 1, "content": "B"},
                    ],
                }
            ],
        )
        self.assertEqual(res.status_code, 400)

    def test_lecturer_bulk_update_deadlines_returns_403(self):
        self.client.force_authenticate(user=self.lecturer_a)
        res = self.client.patch(
            "/syllabuses/bulk-update-deadlines/",
            data={"syllabus_ids": [self.syllabus.id]},
            format="json",
        )
        self.assertEqual(res.status_code, 403)

    def test_leader_from_different_faculty_approve_is_denied(self):
        self.syllabus.status = "Submitted"
        self.syllabus.save(update_fields=["status"])
        self.client.force_authenticate(user=self.other_leader)
        res = self.client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertIn(res.status_code, (403, 404))

    def test_export_unapproved_syllabus_returns_409(self):
        self.client.force_authenticate(user=self.lecturer_a)
        res = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res.status_code, 409)

    def test_export_nonexistent_syllabus_returns_404(self):
        self.client.force_authenticate(user=self.lecturer_a)
        self.assertEqual(self.client.get("/export-syllabus/999999/").status_code, 404)

    def test_export_docx_rbac_only_owner_admin_and_same_faculty_leader(self):
        import io
        from unittest.mock import patch

        admin_user = User.objects.create_user(
            username="admin_exp_rbac", password="Password123!", user_role="admin", is_staff=True
        )
        specialist_user = User.objects.create_user(
            username="spec_exp_rbac", password="Password123!", user_role="specialist"
        )
        other_lecturer = User.objects.create_user(
            username="lec_other_exp_rbac", password="Password123!", user_role="lecturer"
        )
        Lecturer.objects.create(
            user=other_lecturer, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.LECTURER
        )
        same_leader = User.objects.create_user(
            username="leader_same_exp_rbac", password="Password123!", user_role="lecturer"
        )
        Lecturer.objects.create(
            user=same_leader, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.DEAN
        )

        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = same_leader
        self.syllabus.save(update_fields=["status", "approved_by"])

        res_anon = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res_anon.status_code, 401)

        for denied_user in (other_lecturer, self.other_leader, specialist_user):
            self.client.force_authenticate(user=denied_user)
            res = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
            self.assertEqual(res.status_code, 403, f"Expected 403 for {denied_user.username}")

        with patch(
            "syllabuses.views.syllabus_views.ExportSyllabusDocxView._render_docx",
            return_value=io.BytesIO(b"PK\x03\x04fake"),
        ):
            for allowed_user in (self.lecturer_a, admin_user, same_leader):
                self.client.force_authenticate(user=allowed_user)
                res = self.client.get(f"/export-syllabus/{self.syllabus.id}/")
                self.assertEqual(res.status_code, 200, f"Expected 200 for {allowed_user.username}")
