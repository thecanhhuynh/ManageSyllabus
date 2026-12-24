from types import SimpleNamespace
from unittest.mock import MagicMock

from django.test import TestCase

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
from syllabuses.core.perms import IsAdmin, IsSpecialist
from syllabuses.strategies import (
    DefaultStrategy,
    ReferenceStrategy,
    SelectionStrategy,
    TableStrategy,
    TextStrategy,
)


class SubSectionStrategiesPositiveTestCase(TestCase):
    """Kiểm thử positive cho DefaultStrategy, TextStrategy, TableStrategy, SelectionStrategy, ReferenceStrategy."""

    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT")
        self.user = User.objects.create_user(
            username="lec_strat_pos", password="StrongPassword123!", user_role="user"
        )
        self.lecturer = Lecturer.objects.create(user=self.user, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=45)
        self.subject = Subject.objects.create(name="CSDL", code="DB101", credit=self.credit)
        self.tpl1 = TemplateSyllabus.objects.create(name="T1", version="v1.0", is_active=False)
        self.tpl2 = TemplateSyllabus.objects.create(name="T2", version="v2.0", is_active=False)
        self.tpl_main1 = TemplateMainSection.objects.create(
            template=self.tpl1, name="M1", code="m1", position=1
        )
        self.tpl_main2 = TemplateMainSection.objects.create(
            template=self.tpl2, name="M1", code="m1", position=1
        )
        self.syllabus = Syllabus.objects.create(
            name="Đề cương CSDL",
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=self.tpl1,
        )
        self.syl_main = MainSection.objects.create(
            syllabus=self.syllabus, name="M1", code="m1", position=1
        )

    def test_default_strategy_upsert_and_clone(self):
        strat = DefaultStrategy()
        created = strat.upsert_template(
            self.tpl_main1,
            {"name": "Mục cơ bản", "code": "basic_1", "position": 1, "type": "custom"},
            {},
            None,
        )
        updated = strat.upsert_template(
            self.tpl_main1,
            {"name": "Mục cơ bản mới", "position": 2},
            {created.id: created},
            created.id,
        )
        self.assertEqual(updated.id, created.id)
        self.assertEqual(updated.name, "Mục cơ bản mới")

        cloned = strat.clone(updated, self.tpl_main2)
        self.assertNotEqual(cloned.id, updated.id)
        self.assertEqual(cloned.code, "basic_1")
        self.assertEqual(cloned.main_section_id, self.tpl_main2.id)

    def test_text_strategy_upsert_clone_init_and_update_syllabus(self):
        strat = TextStrategy()
        created = strat.upsert_template(
            self.tpl_main1,
            {"name": "Mô tả", "code": "desc", "position": 1, "type": "text"},
            {},
            None,
        )
        self.assertIsInstance(created, TemplateTextSubSection)
        self.assertEqual(created.display_mode, "textarea")

        cloned = strat.clone(created, self.tpl_main2)
        self.assertEqual(cloned.display_mode, "textarea")

        syl_sub = strat.init_syllabus_sub_section(created, self.syl_main)
        self.assertIsInstance(syl_sub, TextSubSection)
        strat.update_syllabus(syl_sub, {"content": "Nội dung học phần"}, self.syllabus, None)
        syl_sub.refresh_from_db()
        self.assertEqual(syl_sub.content, "Nội dung học phần")
        self.assertFalse(syl_sub.requires_update)

    def test_table_strategy_upsert_clone_init_and_update_syllabus(self):
        strat = TableStrategy()
        schema = {"columns": [{"id": "c_1", "headerName": "C1"}], "rows": [{"id": "r_1", "c_1": "V1"}]}
        created = strat.upsert_template(
            self.tpl_main1,
            {"name": "Bảng", "code": "tbl_1", "position": 1, "type": "table", "table_schema": schema},
            {},
            None,
        )
        self.assertIsInstance(created, TemplateTableSubSection)
        cloned = strat.clone(created, self.tpl_main2)
        self.assertEqual(cloned.table_schema, schema)

        syl_sub = strat.init_syllabus_sub_section(created, self.syl_main)
        self.assertIsInstance(syl_sub, TableSubSection)
        new_schema = {"columns": [{"id": "c_1", "headerName": "C1"}], "rows": [{"id": "r_1", "c_1": "Updated"}]}
        strat.update_syllabus(syl_sub, {"table_schema": new_schema}, self.syllabus, None)
        syl_sub.refresh_from_db()
        self.assertEqual(syl_sub.data["rows"][0]["c_1"], "Updated")

    def test_selection_strategy_upsert_clone_init_and_update_syllabus(self):
        grp = AttributeGroup.objects.create(name="Ngôn ngữ")
        val1 = AttributeValue.objects.create(attribute_group=grp, name_value="Tiếng Việt")
        val2 = AttributeValue.objects.create(attribute_group=grp, name_value="Tiếng Anh")

        strat = SelectionStrategy()
        created = strat.upsert_template(
            self.tpl_main1,
            {
                "name": "Ngôn ngữ GD",
                "code": "lang",
                "position": 1,
                "type": "selection",
                "attribute_group_id": grp.id,
            },
            {},
            None,
        )
        self.assertIsInstance(created, TemplateSelectionSubSection)
        cloned = strat.clone(created, self.tpl_main2)
        self.assertEqual(cloned.attribute_group_id, grp.id)

        syl_sub = strat.init_syllabus_sub_section(created, self.syl_main)
        self.assertIsInstance(syl_sub, SelectionSubSection)
        strat.update_syllabus(
            syl_sub,
            {"selected_values": [{"id": val1.id}, val2.id]},
            self.syllabus,
            None,
        )
        self.assertEqual(set(syl_sub.selected_values.values_list("id", flat=True)), {val1.id, val2.id})

    def test_reference_strategy_upsert_clone_init_and_dispatch(self):
        strat = ReferenceStrategy()
        created = strat.upsert_template(
            self.tpl_main1,
            {"name": "Số tín chỉ", "code": "credit", "position": 1, "type": "reference"},
            {},
            None,
        )
        self.assertIsInstance(created, TemplateSubSection)
        cloned = strat.clone(created, self.tpl_main2)
        self.assertEqual(cloned.code, "credit")

        syl_sub = strat.init_syllabus_sub_section(created, self.syl_main)
        self.assertIsInstance(syl_sub, ReferenceSubSection)
        mock_serializer = MagicMock()
        strat.update_syllabus(
            syl_sub,
            {"reference_data": {"number_theory": 3}},
            self.syllabus,
            mock_serializer,
        )
        mock_serializer._update_credit.assert_called_once_with(self.syllabus, {"number_theory": 3})


class PermsAndFiltersPositiveTestCase(TestCase):
    """Kiểm thử positive cho IsSpecialist, IsAdmin và các FilterSet.custom_search."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin_pf_pos", password="StrongPassword123!", email="admin_pf@ou.edu.vn", user_role="admin"
        )
        self.specialist = User.objects.create_user(
            username="spec_pf_pos",
            password="StrongPassword123!",
            first_name="Cường",
            last_name="Đỗ",
            email="spec_pf@ou.edu.vn",
            user_role="specialist",
        )
        self.faculty = Faculty.objects.create(name="Khoa Công nghệ thông tin")
        self.lecturer = Lecturer.objects.create(user=self.specialist, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=45)
        self.subject = Subject.objects.create(name="Trí tuệ nhân tạo", code="AI301", credit=self.credit)
        self.major = Major.objects.create(name="Khoa học dữ liệu", code="KHDL", faculty=self.faculty)
        self.program = TrainingProgram.objects.create(name="KHDL 2026", academic_year=2026, major=self.major)
        self.plo = ProgrammeLearningOutcome.objects.create(name="PLO1", description="Kiến thức nền tảng")
        self.template = TemplateSyllabus.objects.create(name="Template 2026", version="v2.0", is_active=False)
        self.syllabus = Syllabus.objects.create(
            name="Đề cương AI",
            subject=self.subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
            template=self.template,
        )

    def test_permissions_allow_expected_roles(self):
        req_spec = SimpleNamespace(user=self.specialist)
        req_admin = SimpleNamespace(user=self.admin)

        self.assertTrue(IsSpecialist().has_permission(req_spec, None))
        self.assertTrue(IsAdmin().has_permission(req_admin, None))

    def test_all_custom_search_filters_match_expected_records(self):
        self.assertEqual(
            SyllabusFilter().custom_search(Syllabus.objects.all(), "q", "AI301").count(), 1
        )
        self.assertEqual(
            LecturerFilter().custom_search(Lecturer.objects.all(), "q", "Đỗ Cường").count(), 1
        )
        self.assertEqual(
            UserFilter().custom_search(User.objects.all(), "q", "spec_pf@ou").count(), 1
        )
        self.assertEqual(
            SubjectFilter().custom_search(Subject.objects.all(), "q", "Trí tuệ").count(), 1
        )
        self.assertEqual(
            FacultyFilter().custom_search(Faculty.objects.all(), "q", "Công nghệ").count(), 1
        )
        self.assertEqual(
            MajorFilter().custom_search(Major.objects.all(), "q", "dữ liệu").count(), 1
        )
        self.assertEqual(
            TrainingProgramFilter().custom_search(TrainingProgram.objects.all(), "q", "2026").count(), 1
        )
        self.assertEqual(
            ProgrammeLearningOutcomeFilter().custom_search(
                ProgrammeLearningOutcome.objects.all(), "q", "nền tảng"
            ).count(),
            1,
        )
        self.assertEqual(
            TemplateFilter().custom_search(TemplateSyllabus.objects.all(), "q", "v2.0").count(), 1
        )


class StrategiesPermsFiltersExtendedPositiveTestCase(TestCase):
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

    def test_text_upsert_readonly_mode(self):
        res = TextStrategy().upsert_template(
            self.tpl_main1,
            {"name": "Note", "code": "t_ro", "type": "text", "position": 1, "display_mode": "readonly", "place_holder": "Ghi chú"},
            {},
            None,
        )
        self.assertEqual(res.display_mode, "readonly")
        self.assertEqual(res.place_holder, "Ghi chú")

    def test_text_update_syllabus_updates_content(self):
        sub = TextSubSection.objects.create(
            main_section=self.main_sec, name="N", code="t_up", type="text", position=1, content="Cũ"
        )
        TextStrategy().update_syllabus(sub, {"content": "Mới"}, self.syllabus, None)
        sub.refresh_from_db()
        self.assertEqual(sub.content, "Mới")

    def test_text_clone_preserves_display_mode_and_placeholder(self):
        old_sub = TemplateTextSubSection.objects.create(
            main_section=self.tpl_main1,
            name="N",
            code="t_cl",
            type="text",
            position=1,
            display_mode="readonly",
            place_holder="PH",
        )
        cloned = TextStrategy().clone(old_sub, self.tpl_main2)
        self.assertEqual(cloned.display_mode, "readonly")
        self.assertEqual(cloned.place_holder, "PH")

    def test_text_init_syllabus_sub_section(self):
        tpl_sub = TemplateTextSubSection.objects.create(
            main_section=self.tpl_main1,
            name="N",
            code="t_init",
            type="text",
            position=1,
            display_mode="textarea",
            place_holder="Nhập",
        )
        sub = TextStrategy().init_syllabus_sub_section(tpl_sub, self.main_sec)
        self.assertIn(sub.content, (None, ""))
        self.assertEqual(sub.display_mode, "textarea")

    def test_table_update_syllabus(self):
        sub = TableSubSection.objects.create(
            main_section=self.main_sec, name="T", code="tb_u", type="table", position=1, data={}
        )
        TableStrategy().update_syllabus(
            sub, {"table_schema": {"columns": ["A"], "rows": [["1"]]}}, self.syllabus, None
        )
        sub.refresh_from_db()
        self.assertEqual(sub.data, {"columns": ["A"], "rows": [["1"]]})

    def test_table_clone_copies_schema(self):
        old_sub = TemplateTableSubSection.objects.create(
            main_section=self.tpl_main1,
            name="T",
            code="tb_cl",
            type="table",
            position=1,
            table_schema={"columns": ["C1"], "rows": []},
        )
        cloned = TableStrategy().clone(old_sub, self.tpl_main2)
        self.assertEqual(cloned.table_schema, {"columns": ["C1"], "rows": []})

    def test_selection_clone_preserves_group(self):
        group = AttributeGroup.objects.create(name="Ngôn ngữ")
        old_sub = TemplateSelectionSubSection.objects.create(
            main_section=self.tpl_main1,
            name="S",
            code="sel_cl",
            type="selection",
            position=1,
            attribute_group_id=group.id,
        )
        cloned = SelectionStrategy().clone(old_sub, self.tpl_main2)
        self.assertEqual(cloned.attribute_group_id, group.id)

    def test_selection_update_syllabus_m2m(self):
        group = AttributeGroup.objects.create(name="Ngôn ngữ 2")
        v1 = AttributeValue.objects.create(attribute_group=group, name_value="Tiếng Việt")
        v2 = AttributeValue.objects.create(attribute_group=group, name_value="Tiếng Anh")
        sub = SelectionSubSection.objects.create(
            main_section=self.main_sec, name="S", code="sel_u", type="selection", position=1, attribute_group=group
        )
        SelectionStrategy().update_syllabus(
            sub, {"selected_values": [v1.id, v2.id]}, self.syllabus, None
        )
        self.assertEqual(set(sub.selected_values.values_list("id", flat=True)), {v1.id, v2.id})

    def test_selection_init_syllabus_sub_section(self):
        group = AttributeGroup.objects.create(name="Ngôn ngữ 3")
        tpl_sub = TemplateSelectionSubSection.objects.create(
            main_section=self.tpl_main1,
            name="S",
            code="sel_i",
            type="selection",
            position=1,
            attribute_group_id=group.id,
        )
        sub = SelectionStrategy().init_syllabus_sub_section(tpl_sub, self.main_sec)
        self.assertEqual(sub.attribute_group_id, group.id)

    def test_reference_upsert_template(self):
        res = ReferenceStrategy().upsert_template(
            self.tpl_main1, {"name": "Tín chỉ", "code": "credit", "type": "reference", "position": 1}, {}, None
        )
        self.assertEqual(res.code, "credit")

    def test_reference_clone(self):
        old_sub = TemplateSubSection.objects.create(
            main_section=self.tpl_main1, name="Tín chỉ", code="credit", type="reference", position=2
        )
        cloned = ReferenceStrategy().clone(old_sub, self.tpl_main2)
        self.assertEqual(cloned.code, "credit")
        self.assertEqual(cloned.position, 2)

    def test_reference_init_syllabus_sub_section(self):
        tpl_sub = TemplateSubSection.objects.create(
            main_section=self.tpl_main1, name="Tín chỉ", code="credit", type="reference", position=1
        )
        sub = ReferenceStrategy().init_syllabus_sub_section(tpl_sub, self.main_sec)
        self.assertIsInstance(sub, ReferenceSubSection)

    def test_is_specialist_true_for_specialist(self):
        req = SimpleNamespace(user=SimpleNamespace(is_authenticated=True, user_role="specialist", is_superuser=False))
        self.assertTrue(IsSpecialist().has_permission(req, None))

    def test_is_admin_true_for_admin(self):
        req = SimpleNamespace(user=SimpleNamespace(is_authenticated=True, user_role="admin", is_superuser=False))
        self.assertTrue(IsAdmin().has_permission(req, None))

    def test_is_admin_true_for_superuser(self):
        req = SimpleNamespace(user=SimpleNamespace(is_authenticated=True, user_role="user", is_superuser=True))
        self.assertTrue(IsAdmin().has_permission(req, None))

    def test_syllabus_filter_case_insensitive_code(self):
        qs = SyllabusFilter().custom_search(Syllabus.objects.all(), "search", "it201")
        self.assertEqual(qs.count(), 1)

    def test_lecturer_filter_by_name(self):
        qs = LecturerFilter().custom_search(Lecturer.objects.all(), "search", "Nguyễn")
        self.assertGreaterEqual(qs.count(), 1)

    def test_user_filter_by_email(self):
        qs = UserFilter().custom_search(User.objects.all(), "search", "spec@ou")
        self.assertEqual(qs.count(), 1)

    def test_subject_filter_by_name(self):
        qs = SubjectFilter().custom_search(Subject.objects.all(), "search", "python")
        self.assertEqual(qs.count(), 1)

    def test_faculty_and_major_filter(self):
        self.assertGreaterEqual(FacultyFilter().custom_search(Faculty.objects.all(), "search", "CNTT").count(), 1)
        self.assertGreaterEqual(MajorFilter().custom_search(Major.objects.all(), "search", "máy tính").count(), 1)

    def test_tp_and_plo_filter(self):
        self.assertGreaterEqual(
            TrainingProgramFilter().custom_search(TrainingProgram.objects.all(), "search", "K2025").count(), 1
        )
        self.assertGreaterEqual(
            ProgrammeLearningOutcomeFilter().custom_search(ProgrammeLearningOutcome.objects.all(), "search", "PLO1").count(),
            1,
        )

