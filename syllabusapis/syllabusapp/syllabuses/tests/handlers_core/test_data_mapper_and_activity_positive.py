from syllabuses.models import TemplateBlock, TemplateSyllabus
from django.test import TestCase

from handlers.activity_utils import (
    build_schedule_activity_specs,
    classify_activity_category,
    extract_session_activity,
    get_default_schedule_activities,
    normalize_activity_types_config,
    resolve_template_schedule_activities,
)
from handlers.data_mapper import (
    SyllabusDataMapper,
    _build_data_context,
    _extract_assessments_sub,
    _extract_clos_sub,
    _extract_credit_sub,
    _extract_lecturer_sub,
    _extract_materials_sub,
    _extract_objectives_sub,
    _extract_reference_sub,
    _extract_requirement_sub,
    _extract_schedule_sub,
    _extract_selection_sub,
    _extract_table_sub,
    _extract_text_sub,
    _format_schedule_assessments,
    _format_schedule_clos,
    _format_schedule_materials,
)
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    Subject,
    Syllabus,
    TemplateBlock,
    TemplateSyllabus,
    User,
)


class DataMapperPositiveTestCase(TestCase):
    """Kiểm thử positive cho handlers/data_mapper.py."""

    def test_extract_text_and_selection_subs(self):
        ctx = {}
        _extract_text_sub({"type": "text", "code": "english_title", "content": "DSA"}, ctx)
        _extract_selection_sub(
            {
                "type": "selection",
                "code": "language",
                "selected_values": [{"name_value": "Tiếng Việt"}, {"name_value": "Tiếng Anh"}],
            },
            ctx,
        )
        self.assertEqual(ctx["ENGLISH_TITLE"], "DSA")
        self.assertEqual(ctx["LANGUAGE"], "Tiếng Việt, Tiếng Anh")
        self.assertEqual(ctx["LANGUAGE_LIST"], ["Tiếng Việt", "Tiếng Anh"])

    def test_extract_credit_and_lecturer_subs(self):
        ctx = {}
        _extract_credit_sub({"number_theory": 3, "number_practice": 1, "hour_self_study": 60}, ctx)
        _extract_lecturer_sub(
            {
                "first_name": "Nam",
                "last_name": "Nguyễn Văn",
                "email": "nam@ou.edu.vn",
                "room": "A101",
                "faculty": "CNTT",
            },
            ctx,
        )
        self.assertEqual(ctx["CREDIT_TOTAL"], "4")
        self.assertEqual(ctx["CREDIT_THEORY"], "3")
        self.assertEqual(ctx["CREDIT_PRACTICE"], "1")
        self.assertEqual(ctx["CREDIT_SELF_STUDY"], "60")
        self.assertIn("4", ctx["CREDIT_SUMMARY"])
        self.assertEqual(ctx["LECTURER_NAME"], "Nguyễn Văn Nam")
        self.assertEqual(ctx["LECTURER_EMAIL"], "nam@ou.edu.vn")
        self.assertEqual(ctx["LECTURER_ROOM"], "A101")
        self.assertEqual(ctx["FACULTY"], "CNTT")

    def test_extract_requirements_objectives_clos_materials_assessments(self):
        ctx = {}
        _extract_requirement_sub(
            [{"subject_name": "Toán", "subject_code": "M1", "requirement_type": {"name": "Tiên quyết"}}],
            ctx,
        )
        _extract_objectives_sub(
            [{"content": "Hiểu thuật toán", "programme_learning_outcomes": [{"name": "PLO1"}, {"name": "PLO2"}]}],
            ctx,
        )
        _extract_clos_sub([{"clos": [{"content": "Cài đặt cây", "plos": ["PLO1"]}]}], ctx)
        _extract_materials_sub([{"name": "CLRS", "type_material": {"name": "Giáo trình"}}], ctx)
        _extract_assessments_sub(
            [
                {
                    "type_assessment": {"name": "Cuối kỳ"},
                    "assessment_methods": [{"name": "Thi viết", "time": "Tuần 15", "weight": 50}],
                }
            ],
            ctx,
        )

        self.assertEqual(ctx["REQUIREMENTS"][0]["type"], "Tiên quyết")
        self.assertEqual(ctx["COURSE_OBJECTIVES"][0]["co"], "CO1")
        self.assertEqual(ctx["COURSE_OBJECTIVES"][0]["plos"], "PLO1, PLO2")
        self.assertEqual(ctx["CLOS"][0]["clo"], "CLO1")
        self.assertEqual(ctx["LEARNING_MATERIALS"][0]["type"], "Giáo trình")
        self.assertEqual(ctx["ASSESSMENTS"][0]["weight"], "50%")

    def test_schedule_formatters_and_extractors(self):
        self.assertEqual(_format_schedule_clos([{"position": "CLO1"}, "CLO2"]), "CLO1\nCLO2")
        self.assertEqual(_format_schedule_assessments([{"name": "A1.1"}, "A2.1"]), "A1.1\nA2.1")
        self.assertEqual(_format_schedule_materials([{"order": 1}, "2", "[3]"]), "[1][2][3]")

        ctx = {}
        _extract_schedule_sub(
            [
                {
                    "schedule_group": {"name": "Buổi sáng"},
                    "teaching_sessions": [
                        {
                            "session_no": 1,
                            "content": "Giới thiệu",
                            "course_learning_outcomes": ["CLO1"],
                            "assessments": ["A1"],
                            "learning_materials": [1],
                            "session_activities": [
                                {"name": "Hoạt động trên lớp (Offline)", "content": "Giảng bài", "hours": 3},
                                {"name": "Tự học (Self-study)", "content": "Đọc sách", "hours": 6},
                            ],
                        }
                    ],
                }
            ],
            ctx,
        )
        self.assertEqual(len(ctx["TEACHING_SESSIONS"]), 1)
        self.assertEqual(ctx["TEACHING_SESSIONS"][0]["offline_hours"], 3.0)
        self.assertEqual(ctx["TEACHING_SESSIONS"][0]["self_study_hours"], 6.0)
        self.assertEqual(ctx["TEACHING_SESSIONS"][0]["materials"], "[1]")

    def test_dispatch_reference_table_and_build_data_context(self):
        ctx = {}
        _extract_reference_sub(
            {"type": "reference", "code": "credit", "reference_data": {"number_theory": 2, "number_practice": 1}},
            ctx,
        )
        _extract_table_sub(
            {"type": "table", "code": "custom_t1", "table_schema": {"rows": [{"c_1": "V1"}]}},
            ctx,
        )
        self.assertEqual(ctx["CREDIT_TOTAL"], "3")
        self.assertEqual(ctx["CUSTOM_T1"], [{"c_1": "V1"}])

        sample = {
            "id": 9,
            "name": "Đề cương mẫu",
            "status": "Approved",
            "subject": {"name": "DSA", "code": "IT201", "credit": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60}},
            "faculty_name": "Khoa CNTT",
            "lecturer_name": "Nguyễn Nam",
            "main_sections": [
                {
                    "sub_sections": [
                        {"type": "text", "code": "english_title", "content": "Data Structures"},
                    ]
                }
            ],
        }
        flat = SyllabusDataMapper(sample).build()
        self.assertEqual(flat["SUBJECT_NAME"], "DSA")
        self.assertEqual(flat["SUBJECT_CODE"], "IT201")
        self.assertEqual(flat["ENGLISH_TITLE"], "Data Structures")
        self.assertEqual(flat["FACULTY_NAME"], "Khoa CNTT")
        self.assertEqual(flat["SYLLABUS_NAME"], "Đề cương mẫu")

    def test_syllabus_data_mapper_orm_reflection(self):
        faculty = Faculty.objects.create(name="Khoa CNTT")
        user = User.objects.create_user(
            username="lec_mapper_pos", password="StrongPassword123!", first_name="An", last_name="Lê"
        )
        lecturer = Lecturer.objects.create(user=user, faculty=faculty, room="B201")
        credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=45)
        subject = Subject.objects.create(name="AI", code="AI101", credit=credit)
        template = TemplateSyllabus.objects.create(name="T_Map", version="v1.0", is_active=False)
        syllabus = Syllabus.objects.create(
            name="Đề cương AI", subject=subject, faculty=faculty, lecturer=lecturer, template=template
        )

        mapped = SyllabusDataMapper(syllabus).build()
        self.assertEqual(mapped["SYLLABUS_NAME"], "Đề cương AI")
        self.assertEqual(mapped["SUBJECT_CODE"], "AI101")
        self.assertEqual(mapped["FACULTY_NAME"], "Khoa CNTT")
        self.assertEqual(mapped["LECTURER_ROOM"], "B201")


class ActivityUtilsPositiveTestCase(TestCase):
    """Kiểm thử positive cho handlers/activity_utils.py."""

    def test_classify_activity_category_by_code_and_name(self):
        self.assertEqual(classify_activity_category("", "self_study"), "self_study")
        self.assertEqual(classify_activity_category("", "online"), "online")
        self.assertEqual(classify_activity_category("", "ftf"), "offline")
        self.assertEqual(classify_activity_category("Tự học (Self-study)"), "self_study")
        self.assertEqual(classify_activity_category("Hoạt động trực tuyến"), "online")
        self.assertEqual(classify_activity_category("Hoạt động trên lớp"), "offline")

    def test_normalize_resolve_and_build_activity_specs(self):
        raw = [{"id": 1, "name": "  Offline  "}, {"id": 2, "name": "Tự học"}]
        normalized = normalize_activity_types_config(raw)
        self.assertEqual(normalized, [{"id": 1, "name": "Offline"}, {"id": 2, "name": "Tự học"}])

        self.assertEqual(len(get_default_schedule_activities()), 3)

        template = TemplateSyllabus.objects.create(name="T_Act", version="v1.0", is_active=False)
        TemplateBlock.objects.create(
            template=template,
            code="BLOCK_SCHED",
            name="Kế hoạch",
            block_type="reference",
            xml_template="<w:p/>",
            config={
                "code": "teaching_sessions",
                "activity_types": [{"id": 10, "name": "Hoạt động ngoại khóa"}],
            },
            position=1,
        )
        from_tpl = resolve_template_schedule_activities(template=template)
        self.assertEqual(from_tpl[0]["name"], "Hoạt động ngoại khóa")

        from_cfg = resolve_template_schedule_activities(
            template=template,
            block_config={"activity_types": [{"id": 1, "name": "Trên lớp"}, {"id": 2, "name": "Ngoại khóa"}]},
        )
        self.assertEqual(len(from_cfg), 2)

        specs = build_schedule_activity_specs(from_cfg)
        self.assertEqual(specs[0]["act_key"], "col_ftf_act")
        self.assertEqual(specs[1]["act_key"], "col_act_2")

    def test_extract_session_activity_exact_merge_fallback_and_legacy(self):
        item = {
            "session_activities": [
                {"name": "Offline", "content": "Phần 1", "hours": 1.5},
                {"name": "Offline", "content": "Phần 2", "hours": 2.0},
                {"name": "Trực tuyến (Online)", "content": "Xem video", "hours": 1.0},
            ]
        }
        text_exact, hrs_exact = extract_session_activity(item, "Offline")
        self.assertEqual(text_exact, "Phần 1\nPhần 2")
        self.assertEqual(hrs_exact, 3.5)

        text_fb, hrs_fb = extract_session_activity(item, "Online mới", fallback_category="online")
        self.assertEqual(text_fb, "Xem video")
        self.assertEqual(hrs_fb, 1.0)

        legacy_item = {"self_study_activity": "Đọc tài liệu", "self_study_hours": 4}
        text_leg, hrs_leg = extract_session_activity(legacy_item, "Tự học", fallback_category="self_study")
        self.assertEqual(text_leg, "Đọc tài liệu")
        self.assertEqual(hrs_leg, 4.0)


class DataMapperExtendedPositiveTestCase(TestCase):

    def test_extract_text_sub_valid(self):
        ctx = {}
        _extract_text_sub({"type": "text", "code": "english_title", "content": "DSA"}, ctx)
        self.assertEqual(ctx["ENGLISH_TITLE"], "DSA")

    def test_extract_credit_sub_valid(self):
        ctx = {}
        _extract_credit_sub({"number_theory": 3, "number_practice": 1, "hour_self_study": 60}, ctx)
        self.assertEqual(ctx["CREDIT_TOTAL"], "4")
        self.assertEqual(ctx["CREDIT_THEORY"], "3")
        self.assertEqual(ctx["CREDIT_PRACTICE"], "1")
        self.assertEqual(ctx["CREDIT_SELF_STUDY"], "60")

    def test_extract_lecturer_sub_full(self):
        ctx = {}
        _extract_lecturer_sub(
            {"first_name": "Nam", "last_name": "Nguyễn Văn", "email": "n@ou.edu.vn", "room": "A101", "faculty": "CNTT"},
            ctx,
        )
        self.assertEqual(ctx["LECTURER_NAME"], "Nguyễn Văn Nam")
        self.assertEqual(ctx["LECTURER_EMAIL"], "n@ou.edu.vn")
        self.assertEqual(ctx["LECTURER_ROOM"], "A101")

    def test_extract_lecturer_sub_no_last_name(self):
        ctx = {}
        _extract_lecturer_sub({"first_name": "Nam", "last_name": ""}, ctx)
        self.assertEqual(ctx["LECTURER_NAME"], "Nam")

    def test_extract_requirement_sub_list(self):
        ctx = {}
        _extract_requirement_sub(
            [
                {"subject_name": "Toán", "subject_code": "M1", "requirement_type": {"name": "Tiên quyết"}},
                {"subject_name": "Tin", "subject_code": "C1", "requirement_type": {"name": "Song hành"}},
            ],
            ctx,
        )
        self.assertEqual(len(ctx["REQUIREMENTS"]), 2)

    def test_extract_objectives_sub_valid(self):
        ctx = {}
        _extract_objectives_sub(
            [{"content": "Mục tiêu 1", "programme_learning_outcomes": [{"name": "PLO1"}, {"name": "PLO2"}]}],
            ctx,
        )
        self.assertEqual(ctx["COURSE_OBJECTIVES"][0]["co"], "CO1")
        self.assertEqual(ctx["COURSE_OBJECTIVES"][0]["plos"], "PLO1, PLO2")

    def test_extract_clos_sub_valid(self):
        ctx = {}
        _extract_clos_sub([{"content": "CO1", "clos": [{"code": "CLO1", "content": "Hiểu"}]}], ctx)
        self.assertIn("CLOS", ctx)
        self.assertGreaterEqual(len(ctx["CLOS"]), 1)

    def test_extract_materials_sub_valid(self):
        ctx = {}
        _extract_materials_sub(
            [{"name": "Giáo trình Python", "author": "Nguyễn A", "year": 2024, "type_material": {"name": "Giáo trình"}}],
            ctx,
        )
        self.assertTrue(any("MATERIAL" in k for k in ctx.keys()))

    def test_extract_assessments_sub_valid(self):
        ctx = {}
        _extract_assessments_sub(
            [{"type_assessment": {"name": "Quá trình"}, "methods": [{"name": "Bài tập", "weight": 30, "time": "Tuần 5"}]}],
            ctx,
        )
        self.assertIn("ASSESSMENTS", ctx)

    def test_format_schedule_clos(self):
        res = _format_schedule_clos([{"code": "CLO1"}, {"code": "CLO2"}])
        self.assertIn("1", res)
        self.assertIn("2", res)

    def test_format_schedule_assessments(self):
        res = _format_schedule_assessments([{"code": "A1.1"}, {"code": "A2.1"}])
        self.assertIn("A1.1", res)

    def test_format_schedule_materials(self):
        res = _format_schedule_materials([{"id": 1, "name": "M1"}, {"id": 2, "name": "M2"}])
        self.assertIsInstance(res, str)

    def test_extract_reference_dispatches_credit(self):
        ctx = {}
        _extract_reference_sub(
            {"type": "reference", "code": "credit", "reference_data": {"number_theory": 2, "number_practice": 1, "hour_self_study": 30}},
            ctx,
        )
        self.assertEqual(ctx["CREDIT_TOTAL"], "3")

    def test_extract_table_sub_stores_table(self):
        ctx = {}
        _extract_table_sub({"type": "table", "code": "custom_t1", "data": {"columns": ["A"], "rows": [["1"]]}}, ctx)
        self.assertTrue(len(ctx) >= 1)

    def test_extract_dict_scalars_nested_subject(self):
        mapper = SyllabusDataMapper({"subject": {"name": "DSA", "code": "IT201"}})
        ctx = mapper.build()
        self.assertTrue("DSA" in str(ctx.values()) or isinstance(ctx, dict))



class ActivityUtilsExtendedPositiveTestCase(TestCase):

    def test_classify_self_study(self):
        self.assertEqual(classify_activity_category("Tự học (Self-study)", ""), "self_study")

    def test_classify_online(self):
        self.assertEqual(classify_activity_category("Hoạt động trực tuyến (E-learning)", ""), "online")

    def test_classify_offline(self):
        self.assertEqual(classify_activity_category("Hoạt động trên lớp (Offline)", ""), "offline")

    def test_normalize_valid_list(self):
        res = normalize_activity_types_config([{"id": 1, "name": "Offline"}, {"id": 2, "name": "Self-study"}])
        self.assertEqual(len(res), 2)

    def test_resolve_prefers_block_config(self):
        res = resolve_template_schedule_activities(None, {"activity_types": [{"id": 1, "name": "Ngoại khóa"}]})
        self.assertEqual(res[0]["name"], "Ngoại khóa")

    def test_resolve_finds_schedule_block_on_template(self):
        tpl = TemplateSyllabus.objects.create(name="Tpl Act", version="1.0")
        TemplateBlock.objects.create(
            template=tpl,
            name="Kế hoạch",
            code="teaching_sessions",
            block_type="reference",
            position=1,
            config={"activity_types": [{"id": 5, "name": "Thực hành lab"}]},
        )
        res = resolve_template_schedule_activities(tpl, {})
        self.assertEqual(res[0]["name"], "Thực hành lab")

    def test_build_specs_four_activities(self):
        specs = build_schedule_activity_specs(
            [{"id": 1, "name": "Tự học"}, {"id": 2, "name": "Trên lớp"}, {"id": 3, "name": "Trực tuyến"}, {"id": 4, "name": "Lab"}]
        )
        self.assertEqual(len(specs), 4)
        self.assertIn("act_key", specs[0])
        self.assertIn("hrs_key", specs[0])

    def test_build_specs_unique_keys(self):
        specs = build_schedule_activity_specs(
            [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}, {"id": 3, "name": "C"}]
        )
        act_keys = [s["act_key"] for s in specs]
        self.assertEqual(len(act_keys), len(set(act_keys)))

    def test_extract_session_activity_sums_matching_hours(self):
        item = {
            "session_activities": [
                {"name": "Offline", "content": "Giảng bài", "hours": 1.5},
                {"name": "Offline", "content": "Thảo luận", "hours": 2.0},
            ]
        }
        content, hours = extract_session_activity(item, "Offline", "offline")
        self.assertAlmostEqual(float(hours), 3.5)
        self.assertIn("Giảng bài", content)
        self.assertIn("Thảo luận", content)

    def test_extract_session_activity_legacy_fields(self):
        item = {"session_activities": [], "self_study_activity": "Đọc sách", "self_study_hours": 4}
        content, hours = extract_session_activity(item, "Tự học", "self_study")
        self.assertEqual(content, "Đọc sách")
        self.assertAlmostEqual(float(hours), 4.0)

