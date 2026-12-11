from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from syllabuses.models import (
    CourseObjective,
    Credit,
    Faculty,
    Lecturer,
    ProgrammeLearningOutcome,
    ScheduleGroup,
    Subject,
    Syllabus,
    TemplateSyllabus,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
    User,
)
from syllabuses.serializer import SyllabusDetailSerializer


class SyllabusEditingUnitNegativeTestCase(TestCase):
    """Unit tests negative cho SyllabusDetailSerializer và phân quyền SyllabusView."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT Neg")
        self.lecturer_user = User.objects.create_user(
            username="lecturer_edit_neg",
            password="Password123!",
            email="lec_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            faculty=self.faculty,
            faculty_role=Lecturer.FacultyRole.LECTURER,
        )
        self.leader_user = User.objects.create_user(
            username="leader_edit_neg",
            password="Password123!",
            email="leader_neg@ou.edu.vn",
            user_role="lecturer",
        )
        self.leader = Lecturer.objects.create(
            user=self.leader_user,
            faculty=self.faculty,
            faculty_role=Lecturer.FacultyRole.DEAN,
        )
        self.credit = Credit.objects.create(
            number_theory=2,
            number_practice=1,
            hour_self_study=60,
        )
        self.other_credit = Credit.objects.create(
            number_theory=2,
            number_practice=0,
            hour_self_study=30,
        )
        self.subject = Subject.objects.create(
            code="IT201",
            name="Cau truc du lieu",
            credit=self.credit,
        )
        self.other_subject = Subject.objects.create(
            code="IT200",
            name="Lap trinh co ban",
            credit=self.other_credit,
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Chuan Neg",
            version="v1.0",
            is_active=True,
        )
        self.syllabus = Syllabus.objects.create(
            name="De cuong IT201",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.template,
            status="Draft",
            revision=2,
        )
        self.client = APIClient()

    def test_update_mismatched_revision_raises_validation_error(self):
        serializer = SyllabusDetailSerializer(
            instance=self.syllabus,
            data={"revision": 1, "main_sections": []},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        with self.assertRaises(ValidationError):
            serializer.save()

    def test_update_requirement_subjects_duplicate_id_raises_error(self):
        type_req = TypeRequirement.objects.create(name="Hoc truoc")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        ref_data = [
            {"subject_id": self.other_subject.id, "requirement_type": {"id": type_req.id}},
            {"subject_id": self.other_subject.id, "requirement_type": {"id": type_req.id}},
        ]
        with self.assertRaises(ValidationError):
            serializer._update_requirement_subjects(self.syllabus, ref_data)

    def test_update_requirement_subjects_same_as_main_subject_raises_error(self):
        type_req = TypeRequirement.objects.create(name="Song hanh")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        ref_data = [
            {"subject_id": self.subject.id, "requirement_type": {"id": type_req.id}}
        ]
        with self.assertRaises(ValidationError):
            serializer._update_requirement_subjects(self.syllabus, ref_data)

    def test_update_objective_outcomes_missing_plo_raises_error(self):
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_objective_outcomes(
                self.syllabus,
                [{"content": "CO thieu PLO", "programme_learning_outcomes": []}],
            )

    def test_update_course_learning_outcomes_invalid_rating_raises_error(self):
        plo = ProgrammeLearningOutcome.objects.create(name="PLO9", description="Test")
        co = CourseObjective.objects.create(
            syllabus=self.syllabus,
            content="CO",
            position=1,
        )
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_course_learning_outcomes(
                self.syllabus,
                [
                    {
                        "id": co.id,
                        "clos": [
                            {
                                "content": "CLO",
                                "plos": [{"plo_id": plo.id, "rating": 6}],
                            }
                        ],
                    }
                ],
            )

    def test_update_learning_material_duplicate_name_raises_error(self):
        type_mat = TypeLearningMaterial.objects.create(name="Tham khao")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_learning_material(
                self.syllabus,
                [
                    {"name": "Book A", "type_material": {"id": type_mat.id}},
                    {"name": "book a", "type_material": {"id": type_mat.id}},
                ],
            )

    def test_update_assessment_total_weight_not_100_raises_error(self):
        type_ass = TypeAssessment.objects.create(name="Giua ky")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_assessment(
                self.syllabus,
                [
                    {
                        "type_assessment": {"id": type_ass.id},
                        "assessment_methods": [{"name": "Test", "weight": 99}],
                    }
                ],
            )

    def test_update_assessment_negative_weight_raises_error(self):
        type_ass = TypeAssessment.objects.create(name="Cuoi ky")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_assessment(
                self.syllabus,
                [
                    {
                        "type_assessment": {"id": type_ass.id},
                        "assessment_methods": [
                            {"name": "A", "weight": -10},
                            {"name": "B", "weight": 110},
                        ],
                    }
                ],
            )

    def test_update_teaching_schedule_duplicate_session_no_raises_error(self):
        group = ScheduleGroup.objects.create(name="Thuc hanh")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        with self.assertRaises(ValidationError):
            serializer._update_teaching_schedule(
                self.syllabus,
                [
                    {
                        "schedule_group": {"id": group.id},
                        "teaching_sessions": [
                            {"session_no": 2, "content": "Buoi 2A"},
                            {"session_no": 2, "content": "Buoi 2B"},
                        ],
                    }
                ],
            )

    def test_lecturer_patch_approved_syllabus_returns_400(self):
        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.leader_user
        self.syllabus.save()
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.patch(
            f"/syllabuses/{self.syllabus.id}/",
            data={"revision": 2, "name": "Sua trai phep"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_lecturer_approve_syllabus_returns_403(self):
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res.status_code, 403)

    def test_lecturer_unapprove_syllabus_returns_403(self):
        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.leader_user
        self.syllabus.save()
        self.client.force_authenticate(user=self.lecturer_user)
        res = self.client.post(
            f"/syllabuses/{self.syllabus.id}/unapprove/",
            data={"reason": "Khong du quyen"},
            format="json",
        )
        self.assertEqual(res.status_code, 403)
