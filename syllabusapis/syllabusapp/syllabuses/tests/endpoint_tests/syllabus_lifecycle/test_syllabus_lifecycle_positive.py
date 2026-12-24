from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    Assessment,
    CloPloAssociation,
    CourseLearningOutcome,
    CourseObjective,
    Credit,
    CustomColumn,
    Faculty,
    Lecturer,
    MainSection,
    Method,
    ProgrammeLearningOutcome,
    ReferenceSubSection,
    RequirementSubject,
    ScheduleGroup,
    Subject,
    Syllabus,
    SyllabusLearningMaterial,
    SyllabusSignature,
    TeachingSession,
    TemplateSyllabus,
    TextSubSection,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
    User,
)


class SyllabusLifecycleEndpointPositiveTestCase(TestCase):
    """Endpoint tests positive phủ đầy đủ vòng đời Syllabus và cả 8 Reference SubSections."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Syl EP Pos")
        self.specialist = User.objects.create_user(
            username="spec_syl_pos",
            password="Password123!",
            email="spec_syl@ou.edu.vn",
            user_role="specialist",
        )
        self.lecturer_user = User.objects.create_user(
            username="lec_syl_pos",
            password="Password123!",
            email="lec_syl@ou.edu.vn",
            user_role="lecturer",
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            faculty=self.faculty,
            room="P.305",
            faculty_role=Lecturer.FacultyRole.LECTURER,
        )
        self.leader_user = User.objects.create_user(
            username="leader_syl_pos",
            password="Password123!",
            email="leader_syl@ou.edu.vn",
            user_role="lecturer",
        )
        Lecturer.objects.create(
            user=self.leader_user,
            faculty=self.faculty,
            faculty_role=Lecturer.FacultyRole.DEAN,
        )
        self.credit = Credit.objects.create(
            number_theory=2, number_practice=1, hour_self_study=60
        )
        self.req_credit = Credit.objects.create(
            number_theory=2, number_practice=0, hour_self_study=30
        )
        self.subject = Subject.objects.create(
            code="SYL101", name="Mon Syl 101", credit=self.credit
        )
        self.req_subject = Subject.objects.create(
            code="SYL100", name="Mon Tien Quyet 100", credit=self.req_credit
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Syl Pos", version="v1.0", is_active=True
        )
        self.syllabus = Syllabus.objects.create(
            name="DC Syl 101",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.template,
            status="Draft",
            revision=1,
        )
        self.main_sec = MainSection.objects.create(
            syllabus=self.syllabus, name="Muc 1", code="M1", position=1
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.lecturer_user)

    def _patch_reference(self, code, ref_data):
        ref_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec,
            name=code,
            code=code,
            type="reference",
            position=1,
        )
        self.syllabus.refresh_from_db()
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

    def test_list_and_retrieve_syllabus_returns_expected_contract(self):
        list_res = self.client.get("/syllabuses/?page=1&status=Draft")
        self.assertEqual(list_res.status_code, 200)
        self.assertIn("results", list_res.data)

        detail_res = self.client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(detail_res.status_code, 200)
        self.assertEqual(detail_res.data["revision"], 1)

    def test_sub_resource_read_endpoints_return_200(self):
        for suffix in (
            "clos",
            "assessments",
            "learning-materials",
            "signatures",
            "validation-status",
        ):
            res = self.client.get(f"/syllabuses/{self.syllabus.id}/{suffix}/")
            self.assertEqual(res.status_code, 200, f"Failed GET {suffix}")

    def test_specialist_bulk_update_deadlines_returns_200(self):
        self.client.force_authenticate(user=self.specialist)
        res = self.client.patch(
            "/syllabuses/bulk-update-deadlines/",
            data={
                "ids": [self.syllabus.id],
                "start_date": "2026-09-01T00:00:00Z",
                "end_date": "2026-09-10T00:00:00Z",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)

    def test_patch_text_credit_and_lecturer_info_via_http(self):
        text_sub = TextSubSection.objects.create(
            main_section=self.main_sec,
            name="Mo ta",
            code="TXT_1",
            type="text",
            position=1,
            content="Cu",
        )
        credit_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec,
            name="Tin chi",
            code="credit",
            type="reference",
            position=2,
        )
        lec_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec,
            name="GV",
            code="lecturer_info",
            type="reference",
            position=3,
        )
        res = self.client.patch(
            f"/syllabuses/{self.syllabus.id}/",
            data={
                "revision": 1,
                "main_sections": [
                    {
                        "id": self.main_sec.id,
                        "sub_sections": [
                            {"id": text_sub.id, "content": "Moi"},
                            {
                                "id": credit_sub.id,
                                "reference_data": {
                                    "id": self.credit.id,
                                    "number_theory": 3,
                                    "number_practice": 1,
                                    "hour_self_study": 90,
                                },
                            },
                            {"id": lec_sub.id, "reference_data": {"room": "HACK"}},
                        ],
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.credit.refresh_from_db()
        self.lecturer.refresh_from_db()
        self.assertEqual(self.credit.number_theory, 3)
        self.assertEqual(self.lecturer.room, "P.305")

    def test_patch_requirement_subject_co_clo_material_via_http(self):
        type_req = TypeRequirement.objects.create(name="Tien quyet HTTP")
        res_req = self._patch_reference(
            "requirement_subject",
            [{"subject_id": self.req_subject.id, "requirement_type": {"id": type_req.id}}],
        )
        self.assertEqual(res_req.status_code, 200)
        self.assertTrue(
            RequirementSubject.objects.filter(
                subject=self.subject, require_subject=self.req_subject
            ).exists()
        )

        plo = ProgrammeLearningOutcome.objects.create(name="PLO_H", description="Mo ta")
        res_co = self._patch_reference(
            "objective_outcomes",
            [{"content": "CO HTTP", "programme_learning_outcomes": [{"id": plo.id}]}],
        )
        self.assertEqual(res_co.status_code, 200)
        co = CourseObjective.objects.get(syllabus=self.syllabus)

        res_clo = self._patch_reference(
            "course_learning_outcomes",
            [{"id": co.id, "clos": [{"content": "CLO HTTP", "plos": [{"plo_id": plo.id, "rating": 5}]}]}],
        )
        self.assertEqual(res_clo.status_code, 200)
        clo = CourseLearningOutcome.objects.get(course_objective=co)
        self.assertEqual(CloPloAssociation.objects.get(clo=clo, plo=plo).rating, 5)

        type_mat = TypeLearningMaterial.objects.create(name="Giao trinh HTTP")
        res_mat = self._patch_reference(
            "learning_material",
            [{"name": "Clean Architecture", "type_material": {"id": type_mat.id}}],
        )
        self.assertEqual(res_mat.status_code, 200)
        self.assertTrue(
            SyllabusLearningMaterial.objects.filter(syllabus=self.syllabus).exists()
        )

    def test_patch_assessment_and_teaching_sessions_multi_group_via_http(self):
        type_ass = TypeAssessment.objects.create(name="Danh gia HTTP")
        res_ass = self._patch_reference(
            "assessment_method",
            [
                {
                    "type_assessment": {"id": type_ass.id},
                    "assessment_methods": [
                        {"name": "GK", "weight": 30},
                        {"name": "CK", "weight": 70},
                    ],
                }
            ],
        )
        self.assertEqual(res_ass.status_code, 200)

        grp1 = ScheduleGroup.objects.create(name="LT HTTP")
        grp2 = ScheduleGroup.objects.create(name="TH HTTP")
        res_ts = self._patch_reference(
            "teaching_sessions",
            [
                {"schedule_group": {"id": grp1.id}, "teaching_sessions": [{"session_no": 1, "content": "LT 1"}]},
                {"schedule_group": {"id": grp2.id}, "teaching_sessions": [{"session_no": 1, "content": "TH 1"}]},
            ],
        )
        self.assertEqual(res_ts.status_code, 200)
        self.assertEqual(TeachingSession.objects.filter(syllabus=self.syllabus).count(), 2)

    def test_custom_values_post_put_and_get_filter_work_end_to_end(self):
        col = CustomColumn.objects.create(
            template=self.template,
            table_code="credit",
            column_key="custom_credit_001",
            column_label="Ghi chu",
            position=1,
            is_active=True,
        )
        self.assertEqual(
            self.client.post(
                f"/syllabuses/{self.syllabus.id}/custom-values/",
                data={"values": [{"column_id": col.id, "object_id": "10", "value": "V1"}]},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(
                f"/syllabuses/{self.syllabus.id}/custom-values/",
                data={"values": [{"column_id": col.id, "object_id": "10", "value": "V2"}]},
                format="json",
            ).status_code,
            200,
        )
        get_res = self.client.get(
            f"/syllabuses/{self.syllabus.id}/custom-values/?table_code=credit&object_id=10"
        )
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.data[0]["value"], "V2")

    @patch("services.realtime.notify_service._redis_client")
    def test_leader_approve_and_unapprove_transitions_status(self, _mock_redis):
        group = ScheduleGroup.objects.create(name="LT Approve")
        TeachingSession.objects.create(
            syllabus=self.syllabus, schedule_group=group, session_no=1, content="Buoi 1"
        )
        type_ass = TypeAssessment.objects.create(name="Tong ket")
        assessment = Assessment.objects.create(
            syllabus=self.syllabus, type_assessment=type_ass
        )
        Method.objects.create(assessment=assessment, name="Thi", weight=100)
        SyllabusSignature.objects.create(
            syllabus=self.syllabus,
            signer=self.lecturer_user,
            role=SyllabusSignature.SignatureRole.LECTURER,
            status=SyllabusSignature.SignatureStatus.SIGNED,
        )
        self.syllabus.status = "Submitted"
        self.syllabus.save(update_fields=["status"])
        self.client.force_authenticate(user=self.leader_user)

        app_res = self.client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(app_res.status_code, 200)
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, "Approved")

        unapp_res = self.client.post(
            f"/syllabuses/{self.syllabus.id}/unapprove/",
            data={"reason": "Bo sung tai lieu"},
            format="json",
        )
        self.assertEqual(unapp_res.status_code, 200)
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, "Draft")
