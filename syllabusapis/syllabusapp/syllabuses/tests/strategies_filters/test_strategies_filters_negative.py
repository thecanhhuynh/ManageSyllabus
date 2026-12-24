from types import SimpleNamespace
from unittest.mock import MagicMock

from django.test import TestCase
from rest_framework.exceptions import ValidationError

from syllabuses.core.filters import (
    FacultyFilter,
    LecturerFilter,
    MajorFilter,
    ProgrammeLearningOutcomeFilter,
    SubjectFilter,
    SyllabusFilter,
    TemplateFilter,
    TrainingProgramFilter,
    UserFilter,
)
from syllabuses.models import (
    AttributeGroup,
    AttributeValue,
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    Major,
    ProgrammeLearningOutcome,
    ReferenceSubSection,
    SelectionSubSection,
    Subject,
    Syllabus,
    TableSubSection,
    TemplateBlock,
    TemplateMainSection,
    TemplateSelectionSubSection,
    TemplateSubSection,
    TemplateSyllabus,
    TemplateTableSubSection,
    TemplateTextSubSection,
    TextSubSection,
    TrainingProgram,
    User,
)
from syllabuses.strategies import (
    DefaultStrategy,
    ReferenceStrategy,
    SelectionStrategy,
    TableStrategy,
    TextStrategy,
)
from syllabuses.core.perms import IsAdmin, IsSpecialist
from syllabuses.strategies import ReferenceStrategy, SelectionStrategy, TableStrategy


class StrategiesPermsFiltersNegativeTestCase(TestCase):
    """Kiểm thử negative & edge cho Strategies, Permissions và Filters."""

    def setUp(self):
        self.template = TemplateSyllabus.objects.create(name="T_Neg", version="v1.0", is_active=False)
        self.tpl_main = TemplateMainSection.objects.create(
            template=self.template, name="M1", code="m1", position=1
        )
        self.regular_user = User.objects.create_user(
            username="reg_pf_neg", password="StrongPassword123!", user_role="user"
        )
        self.specialist_user = User.objects.create_user(
            username="spec_pf_neg", password="StrongPassword123!", user_role="specialist"
        )

    def test_selection_strategy_raises_validation_error_without_attribute_group(self):
        with self.assertRaises(ValidationError):
            SelectionStrategy().upsert_template(
                self.tpl_main,
                {"name": "Mục lỗi", "code": "sel_err", "position": 1, "type": "selection"},
                {},
                None,
            )

    def test_table_strategy_handles_invalid_json_string_schema(self):
        tpl_tbl = TemplateTableSubSection.objects.create(
            main_section=self.tpl_main,
            name="Bảng lỗi JSON",
            code="bad_json_tbl",
            type="table",
            position=1,
            table_schema="{invalid json",
        )
        schema = TableStrategy()._get_template_schema(tpl_tbl)
        self.assertEqual(schema, {"columns": [], "rows": []})

    def test_reference_strategy_ignores_unknown_code_and_none_reference_data(self):
        mock_serializer = MagicMock()
        mock_sub = MagicMock()
        mock_sub.code = "unknown_ref_code"
        mock_sub.referencesubsection = MagicMock()

        ReferenceStrategy().update_syllabus(mock_sub, {"reference_data": {}}, None, mock_serializer)
        mock_sub.referencesubsection.save.assert_called_once()

        mock_sub.referencesubsection.reset_mock()
        ReferenceStrategy().update_syllabus(mock_sub, {"reference_data": None}, None, mock_serializer)
        mock_sub.referencesubsection.save.assert_not_called()

    def test_permissions_deny_anonymous_and_wrong_roles(self):
        anon_req = SimpleNamespace(user=SimpleNamespace(is_authenticated=False))
        reg_req = SimpleNamespace(user=self.regular_user)
        spec_req = SimpleNamespace(user=self.specialist_user)

        self.assertFalse(IsSpecialist().has_permission(anon_req, None))
        self.assertFalse(IsSpecialist().has_permission(reg_req, None))
        self.assertFalse(IsAdmin().has_permission(anon_req, None))
        self.assertFalse(IsAdmin().has_permission(reg_req, None))
        self.assertFalse(IsAdmin().has_permission(spec_req, None))

    def test_filters_return_full_qs_on_empty_and_zero_on_non_matching_keyword(self):
        Faculty.objects.create(name="Khoa Hóa")
        qs_fac = Faculty.objects.all()
        self.assertEqual(FacultyFilter().custom_search(qs_fac, "q", "").count(), qs_fac.count())
        self.assertEqual(FacultyFilter().custom_search(qs_fac, "q", "khongtontai").count(), 0)
        self.assertEqual(
            TemplateFilter().custom_search(TemplateSyllabus.objects.all(), "q", "khongtontai").count(), 0
        )
        self.assertEqual(
            SyllabusFilter().custom_search(Syllabus.objects.all(), "q", "").count(),
            Syllabus.objects.count(),
        )


class StrategiesPermsFiltersExtendedNegativeTestCase(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT StratComplete")
        self.user = User.objects.create_user(
            username="spec01_cmp",
            email="spec@ou.edu.vn",
            first_name="Văn A",
            last_name="Nguyễn",
            password="StrongPassword123!",
            user_role="specialist",
        )
        self.lecturer = Lecturer.objects.create(user=self.user, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=60)
        self.credit2 = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=45)
        self.subject = Subject.objects.create(name="Cấu trúc dữ liệu", code="IT201", credit=self.credit)
        self.subject2 = Subject.objects.create(name="Lập trình Python", code="PY101", credit=self.credit2)
        self.major = Major.objects.create(name="Khoa học máy tính", faculty=self.faculty)
        self.tp = TrainingProgram.objects.create(name="K2025", major=self.major, academic_year=2025)
        self.plo = ProgrammeLearningOutcome.objects.create(
            name="PLO1", description="Năng lực lập trình"
        )
        self.tpl1 = TemplateSyllabus.objects.create(name="T1 Complete", version="1.0")
        self.tpl2 = TemplateSyllabus.objects.create(name="T2 Complete", version="2.0")
        self.tpl_main1 = TemplateMainSection.objects.create(
            template=self.tpl1, name="M1", code="m1", position=1
        )
        self.tpl_main2 = TemplateMainSection.objects.create(
            template=self.tpl2, name="M1", code="m1", position=1
        )
        self.syllabus = Syllabus.objects.create(
            name="IT201 Syllabus",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.tpl1,
        )
        self.main_sec = MainSection.objects.create(
            syllabus=self.syllabus, name="M1", code="m1", position=1
        )

    def test_default_upsert_updates_existing(self):
        sub = TemplateSubSection.objects.create(
            main_section=self.tpl_main1, name="Cũ", code="d1", type="text", position=1
        )
        res = DefaultStrategy().upsert_template(
            self.tpl_main1, {"name": "Mới", "code": "d1", "type": "text", "position": 2}, {sub.id: sub}, sub.id
        )
        self.assertEqual(res.id, sub.id)
        self.assertEqual(res.name, "Mới")

    def test_default_upsert_creates_new(self):
        res = DefaultStrategy().upsert_template(
            self.tpl_main1, {"name": "Mục mới", "code": "d2", "type": "text", "position": 3}, {}, None
        )
        self.assertIsNotNone(res.id)
        self.assertEqual(res.code, "d2")

    def test_default_clone_vietnamese_position_zero(self):
        old_sub = TemplateSubSection.objects.create(
            main_section=self.tpl_main1, name="Mục tiếng Việt có dấu", code="vn_0", type="text", position=0
        )
        cloned = DefaultStrategy().clone(old_sub, self.tpl_main2)
        self.assertNotEqual(cloned.id, old_sub.id)
        self.assertEqual(cloned.name, "Mục tiếng Việt có dấu")
        self.assertEqual(cloned.position, 0)

    def test_text_upsert_defaults_textarea(self):
        res = TextStrategy().upsert_template(
            self.tpl_main1, {"name": "Note", "code": "t_def", "type": "text", "position": 1}, {}, None
        )
        self.assertEqual(res.display_mode, "textarea")

    def test_text_init_fallback_when_not_subclass(self):
        base_sub = TemplateSubSection.objects.create(
            main_section=self.tpl_main1, name="Base", code="t_base", type="text", position=1
        )
        sub = TextStrategy().init_syllabus_sub_section(base_sub, self.main_sec)
        self.assertIsInstance(sub, TextSubSection)

    def test_table_upsert_none_schema(self):
        res = TableStrategy().upsert_template(
            self.tpl_main1,
            {"name": "T", "code": "tb_none", "type": "table", "position": 1, "table_schema": None},
            {},
            None,
        )
        self.assertIsInstance(res, TemplateTableSubSection)

    def test_table_get_template_schema_fallback_block(self):
        tpl_sub = TemplateTableSubSection.objects.create(
            main_section=self.tpl_main1, name="T", code="tb_blk", type="table", position=1, table_schema={}
        )
        self.assertEqual(TableStrategy()._get_template_schema(tpl_sub), {"columns": [], "rows": []})

    def test_selection_upsert_none_group(self):
        group = AttributeGroup.objects.create(name="Ngôn ngữ 0")
        res = SelectionStrategy().upsert_template(
            self.tpl_main1,
            {"name": "S", "code": "sel_none", "type": "selection", "position": 1, "attribute_group_id": group.id},
            {},
            None,
        )
        self.assertIsInstance(res, TemplateSelectionSubSection)

    def test_is_specialist_false_for_non_specialist_role(self):
        req = SimpleNamespace(user=SimpleNamespace(is_authenticated=True, user_role="admin", is_superuser=True))
        self.assertFalse(IsSpecialist().has_permission(req, None))

    def test_template_filter_no_match_returns_empty(self):
        qs = TemplateFilter().custom_search(TemplateSyllabus.objects.all(), "search", "khongtontai_xyz")
        self.assertEqual(qs.count(), 0)

