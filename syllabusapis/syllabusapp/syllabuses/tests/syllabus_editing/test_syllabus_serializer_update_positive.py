from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from syllabuses.models import (
    Assessment,
    AttributeGroup,
    AttributeValue,
    CloPloAssociation,
    CourseLearningOutcome,
    CourseObjective,
    Credit,
    CustomColumn,
    CustomColumnValue,
    Faculty,
    LearningMaterial,
    Lecturer,
    MainSection,
    Method,
    ProgrammeLearningOutcome,
    ReferenceSubSection,
    RequirementSubject,
    ScheduleGroup,
    SelectionSubSection,
    Subject,
    Syllabus,
    SyllabusLearningMaterial,
    TableSubSection,
    TeachingSession,
    TeachingSessionActivity,
    TemplateSyllabus,
    TextSubSection,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
    User,
)
from syllabuses.serializer import SyllabusDetailSerializer


class SyllabusEditingUnitPositiveTestCase(TestCase):
    """Unit tests positive cho SyllabusDetailSerializer và SyllabusView."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT")
        self.user = User.objects.create_user(
            username="lecturer_edit_pos",
            password="Password123!",
            email="lec_pos@ou.edu.vn",
            first_name="Nguyen",
            last_name="An",
            user_role="lecturer",
        )
        self.lecturer = Lecturer.objects.create(
            user=self.user,
            faculty=self.faculty,
            room="P.301",
            faculty_role=Lecturer.FacultyRole.LECTURER,
        )
        self.credit = Credit.objects.create(
            number_theory=2,
            number_practice=1,
            hour_self_study=60,
        )
        self.req_credit = Credit.objects.create(
            number_theory=2,
            number_practice=0,
            hour_self_study=30,
        )
        self.subject = Subject.objects.create(
            code="IT101",
            name="Nhap mon CNTT",
            credit=self.credit,
        )
        self.req_subject = Subject.objects.create(
            code="IT100",
            name="Tin hoc dai cuong",
            credit=self.req_credit,
        )
        self.template = TemplateSyllabus.objects.create(
            name="Mau Chuan Pos",
            version="v1.0",
            is_active=True,
        )
        self.syllabus = Syllabus.objects.create(
            name="De cuong IT101",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.template,
            status="Draft",
            revision=1,
        )
        self.main_sec_1 = MainSection.objects.create(
            syllabus=self.syllabus,
            name="Thong tin chung",
            code="MAIN_1",
            position=1,
        )
        self.main_sec_2 = MainSection.objects.create(
            syllabus=self.syllabus,
            name="Noi dung chi tiet",
            code="MAIN_2",
            position=2,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _run_serializer_update(self, payload):
        serializer = SyllabusDetailSerializer(
            instance=self.syllabus,
            data=payload,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        return serializer.save()

    def test_update_delta_custom_subsections_increments_revision(self):
        text_sub = TextSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Mo ta",
            code="SEC_TEXT",
            type="text",
            position=1,
            content="Old",
            requires_update=True,
        )
        group = AttributeGroup.objects.create(name="Hinh thuc")
        val = AttributeValue.objects.create(attribute_group=group, name_value="Bat buoc")
        sel_sub = SelectionSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Loai mon",
            code="SEC_SEL",
            type="selection",
            position=2,
            attribute_group=group,
        )
        table_sub = TableSubSection.objects.create(
            main_section=self.main_sec_2,
            name="Bang phu",
            code="SEC_TBL",
            type="table",
            position=1,
            data={"columns": ["A"], "rows": []},
        )
        payload = {
            "revision": 1,
            "main_sections": [
                {
                    "id": self.main_sec_1.id,
                    "sub_sections": [
                        {"id": text_sub.id, "content": "New Content"},
                        {"id": sel_sub.id, "selected_values": [val.id]},
                    ],
                },
                {
                    "id": self.main_sec_2.id,
                    "sub_sections": [
                        {
                            "id": table_sub.id,
                            "table_schema": {"columns": ["A"], "rows": [["v1"]]},
                        }
                    ],
                },
            ],
        }
        updated = self._run_serializer_update(payload)
        text_sub.refresh_from_db()
        sel_sub.refresh_from_db()
        table_sub.refresh_from_db()
        self.assertEqual(updated.revision, 2)
        self.assertEqual(text_sub.content, "New Content")
        self.assertFalse(text_sub.requires_update)
        self.assertEqual(list(sel_sub.selected_values.values_list("id", flat=True)), [val.id])
        self.assertEqual(table_sub.data["rows"], [["v1"]])

    def test_update_credit_reference_persists_new_values(self):
        ref_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Tin chi",
            code="credit",
            type="reference",
            position=1,
            requires_update=True,
        )
        payload = {
            "revision": 1,
            "main_sections": [
                {
                    "id": self.main_sec_1.id,
                    "sub_sections": [
                        {
                            "id": ref_sub.id,
                            "reference_data": {
                                "id": self.credit.id,
                                "number_theory": 3,
                                "number_practice": 1,
                                "hour_self_study": 90,
                            },
                        }
                    ],
                }
            ],
        }
        self._run_serializer_update(payload)
        self.credit.refresh_from_db()
        ref_sub.refresh_from_db()
        self.assertEqual(self.credit.number_theory, 3)
        self.assertEqual(self.credit.number_practice, 1)
        self.assertEqual(self.credit.hour_self_study, 90)
        self.assertFalse(ref_sub.requires_update)

    def test_update_requirement_subjects_creates_relation(self):
        type_req = TypeRequirement.objects.create(name="Tien quyet")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_requirement_subjects(
            self.syllabus,
            [
                {
                    "subject_id": self.req_subject.id,
                    "requirement_type": {"id": type_req.id},
                }
            ],
        )
        rel = RequirementSubject.objects.get(
            subject=self.subject,
            require_subject=self.req_subject,
        )
        self.assertEqual(rel.type_requirement, type_req)

    def test_update_objective_outcomes_creates_and_links_plo(self):
        plo = ProgrammeLearningOutcome.objects.create(
            name="PLO1",
            description="Kien thuc nen tang",
        )
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_objective_outcomes(
            self.syllabus,
            [
                {
                    "content": "Nam vung kien thuc co ban",
                    "programme_learning_outcomes": [{"id": plo.id}],
                }
            ],
        )
        co = CourseObjective.objects.get(syllabus=self.syllabus)
        self.assertEqual(co.content, "Nam vung kien thuc co ban")
        self.assertEqual(
            list(co.programme_learning_outcomes.values_list("id", flat=True)),
            [plo.id],
        )

    def test_update_course_learning_outcomes_creates_clo_and_plo_rating(self):
        plo = ProgrammeLearningOutcome.objects.create(
            name="PLO2",
            description="Ky nang thuc hanh",
        )
        co = CourseObjective.objects.create(
            syllabus=self.syllabus,
            content="CO1",
            position=1,
        )
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_course_learning_outcomes(
            self.syllabus,
            [
                {
                    "id": co.id,
                    "clos": [
                        {
                            "content": "CLO1 thuc hanh tot",
                            "plos": [{"plo_id": plo.id, "rating": 4}],
                        }
                    ],
                }
            ],
        )
        clo = CourseLearningOutcome.objects.get(course_objective=co)
        assoc = CloPloAssociation.objects.get(clo=clo, plo=plo)
        self.assertEqual(clo.content, "CLO1 thuc hanh tot")
        self.assertEqual(assoc.rating, 4)

    def test_update_learning_material_creates_material_by_type(self):
        type_mat = TypeLearningMaterial.objects.create(name="Giao trinh chinh")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_learning_material(
            self.syllabus,
            [
                {
                    "name": "Clean Code",
                    "type_material": {"id": type_mat.id},
                }
            ],
        )
        link = SyllabusLearningMaterial.objects.get(syllabus=self.syllabus)
        self.assertEqual(link.learning_material.name, "Clean Code")
        self.assertEqual(link.type_material, type_mat)

    def test_update_assessment_valid_total_weight_100_persists(self):
        type_ass = TypeAssessment.objects.create(name="Qua trinh")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_assessment(
            self.syllabus,
            [
                {
                    "type_assessment": {"id": type_ass.id},
                    "assessment_methods": [
                        {"name": "Bai tap", "weight": 40},
                        {"name": "Thi cuoi ky", "weight": 60},
                    ],
                }
            ],
        )
        assessment = Assessment.objects.get(
            syllabus=self.syllabus,
            type_assessment=type_ass,
        )
        weights = list(
            Method.objects.filter(assessment=assessment).values_list(
                "weight", flat=True
            )
        )
        self.assertEqual(sum(weights), 100)

    def test_update_teaching_schedule_saves_sessions_and_activities(self):
        group = ScheduleGroup.objects.create(name="Ly thuyet")
        serializer = SyllabusDetailSerializer(instance=self.syllabus)
        serializer._update_teaching_schedule(
            self.syllabus,
            [
                {
                    "schedule_group": {"id": group.id},
                    "teaching_sessions": [
                        {
                            "session_no": 1,
                            "content": "Tong quan mon hoc",
                            "session_activities": [
                                {"name": "Offline", "content": "Giang bai", "hours": 3}
                            ],
                        }
                    ],
                }
            ],
        )
        session = TeachingSession.objects.get(syllabus=self.syllabus, session_no=1)
        activity = TeachingSessionActivity.objects.get(teaching_session=session)
        self.assertEqual(session.content, "Tong quan mon hoc")
        self.assertEqual(activity.hours, 3.0)

    def test_custom_values_endpoint_stores_string_object_id(self):
        col = CustomColumn.objects.create(
            template=self.template,
            table_code="course_learning_outcomes",
            column_key="custom_course_learning_outcomes_001",
            column_label="Ghi chu",
            position=1,
            is_active=True,
        )
        res = self.client.post(
            f"/syllabuses/{self.syllabus.id}/custom-values/",
            data={
                "values": [
                    {"column_id": col.id, "object_id": "clo_row_1", "value": "Dat chuan"}
                ]
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        saved = CustomColumnValue.objects.get(
            column=col,
            object_id="clo_row_1",
        )
        self.assertEqual(saved.value, "Dat chuan")
        self.assertIsInstance(saved.object_id, str)

    @patch("services.realtime.notify_service._redis_client")
    def test_lecturer_info_reference_update_does_not_mutate_lecturer(self, _mock_redis):
        ref_sub = ReferenceSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Thong tin GV",
            code="lecturer_info",
            type="reference",
            position=2,
            requires_update=True,
        )
        payload = {
            "revision": 1,
            "main_sections": [
                {
                    "id": self.main_sec_1.id,
                    "sub_sections": [
                        {"id": ref_sub.id, "reference_data": {"room": "HACKED"}}
                    ],
                }
            ],
        }
        self._run_serializer_update(payload)
        self.lecturer.refresh_from_db()
        ref_sub.refresh_from_db()
        self.assertEqual(self.lecturer.room, "P.301")
        self.assertFalse(ref_sub.requires_update)

    def test_subject_linked_text_subsections_resolve_from_subject_and_ignore_patch(self):
        from syllabuses.serializer import TextSubSectionSerializer

        name_sub = TextSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Ten mon TV",
            code="subject_name_vi",
            type="text",
            position=3,
            content="Old wrong name",
            display_mode="textarea",
            requires_update=True,
        )
        code_sub = TextSubSection.objects.create(
            main_section=self.main_sec_1,
            name="Ma mon",
            code="subject_code",
            type="text",
            position=4,
            content="WRONG",
            display_mode="textarea",
            requires_update=True,
        )

        serialized_name = TextSubSectionSerializer(name_sub).data
        serialized_code = TextSubSectionSerializer(code_sub).data
        self.assertEqual(serialized_name["content"], "Nhap mon CNTT")
        self.assertEqual(serialized_name["display_mode"], "readonly")
        self.assertEqual(serialized_code["content"], "IT101")
        self.assertEqual(serialized_code["display_mode"], "readonly")

        payload = {
            "revision": 1,
            "main_sections": [
                {
                    "id": self.main_sec_1.id,
                    "sub_sections": [
                        {"id": name_sub.id, "content": "HACKED NAME"},
                        {"id": code_sub.id, "content": "HACK999"},
                    ],
                }
            ],
        }
        self._run_serializer_update(payload)
        name_sub.refresh_from_db()
        code_sub.refresh_from_db()
        self.assertEqual(name_sub.content, "Nhap mon CNTT")
        self.assertEqual(code_sub.content, "IT101")
        self.assertEqual(name_sub.display_mode, "readonly")
        self.assertFalse(name_sub.requires_update)
