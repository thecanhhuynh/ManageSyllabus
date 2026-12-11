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
    _extract_text_sub,
    _format_schedule_assessments,
    _format_schedule_clos,
    _format_schedule_materials,
)


class DataMapperAndActivityNegativeTestCase(TestCase):
    """Kiểm thử negative & edge cho data_mapper.py và activity_utils.py."""

    def test_data_mapper_extractors_handle_invalid_types_and_empty_inputs(self):
        ctx = {}
        _extract_text_sub({"type": "selection", "code": "x", "content": "y"}, ctx)
        _extract_text_sub({"type": "text", "code": "   ", "content": None}, ctx)
        _extract_selection_sub({"type": "text", "code": "x"}, ctx)
        _extract_credit_sub(None, ctx)
        _extract_credit_sub(["bad"], ctx)
        _extract_lecturer_sub(None, ctx)
        _extract_requirement_sub({"not": "list"}, ctx)
        _extract_objectives_sub(None, ctx)
        _extract_clos_sub("bad", ctx)
        _extract_materials_sub(None, ctx)
        _extract_assessments_sub(None, ctx)
        _extract_schedule_sub("bad", ctx)
        _extract_reference_sub({"type": "reference", "code": "unknown_ref", "reference_data": {}}, ctx)
        self.assertEqual(ctx, {})

    def test_data_mapper_credit_and_lecturer_null_fields(self):
        ctx = {}
        _extract_credit_sub({"number_theory": None, "number_practice": None, "hour_self_study": None}, ctx)
        _extract_lecturer_sub({"first_name": "Nam", "last_name": ""}, ctx)
        self.assertEqual(ctx["CREDIT_TOTAL"], "0")
        self.assertEqual(ctx["LECTURER_NAME"], "Nam")

    def test_schedule_formatters_and_build_context_empty_or_invalid(self):
        self.assertEqual(_format_schedule_clos([]), "")
        self.assertEqual(_format_schedule_assessments(None), "")
        self.assertEqual(_format_schedule_materials([]), "")
        self.assertEqual(_build_data_context("not-a-dict"), {})
        self.assertEqual(_build_data_context({"main_sections": [{"no_subs": True}]})["SYLLABUS_NAME"], "")

        mapper = SyllabusDataMapper({})
        self.assertEqual(mapper._call_method_safely(lambda x: x), None)
        self.assertEqual(mapper.build()["SYLLABUS_NAME"], "")

    def test_activity_utils_negative_and_edge_cases(self):
        self.assertEqual(classify_activity_category("Hoạt động ngoại khóa", ""), "")
        self.assertEqual(normalize_activity_types_config(None), [])
        self.assertEqual(normalize_activity_types_config("bad"), [])
        self.assertEqual(normalize_activity_types_config([123, None, {"id": 1, "name": "   "}]), [])

        self.assertEqual(len(resolve_template_schedule_activities(None, None)), 3)
        self.assertEqual(len(resolve_template_schedule_activities(None, {"activity_types": []})), 3)
        self.assertEqual(len(build_schedule_activity_specs([])), 3)

        self.assertEqual(extract_session_activity(None, "Offline"), ("", 0.0))
        self.assertEqual(extract_session_activity({}, "Offline"), ("", 0.0))
        self.assertEqual(
            extract_session_activity({"session_activities": [{"name": "A", "content": "X", "hours": 1}]}, "B"),
            ("", 0.0),
        )


class DataMapperExtendedNegativeTestCase(TestCase):

    def test_extract_text_sub_wrong_type_ignored(self):
        ctx = {}
        _extract_text_sub({"type": "selection", "code": "x", "content": "Y"}, ctx)
        self.assertEqual(ctx, {})

    def test_extract_text_sub_blank_code_ignored(self):
        ctx = {}
        _extract_text_sub({"type": "text", "code": " ", "content": None}, ctx)
        self.assertNotIn("", ctx)

    def test_extract_selection_empty_list(self):
        ctx = {}
        _extract_selection_sub({"type": "selection", "code": "language", "selected_values": []}, ctx)
        self.assertEqual(ctx["LANGUAGE"], "")
        self.assertEqual(ctx["LANGUAGE_LIST"], [])

    def test_extract_selection_skips_missing_name_value(self):
        ctx = {}
        _extract_selection_sub(
            {"type": "selection", "code": "lang", "selected_values": [{"name_value": ""}, {}, {"name_value": "EN"}]},
            ctx,
        )
        self.assertEqual(ctx["LANG_LIST"], ["EN"])

    def test_extract_credit_sub_none_values(self):
        ctx = {}
        _extract_credit_sub({"number_theory": None, "number_practice": None, "hour_self_study": None}, ctx)
        self.assertEqual(ctx["CREDIT_TOTAL"], "0")

    def test_extract_credit_sub_invalid_type(self):
        ctx = {}
        _extract_credit_sub(["not-a-dict"], ctx)
        self.assertEqual(ctx, {})

    def test_extract_lecturer_sub_none(self):
        ctx = {}
        _extract_lecturer_sub(None, ctx)
        self.assertEqual(ctx, {})

    def test_extract_requirement_sub_none_type(self):
        ctx = {}
        _extract_requirement_sub([{"subject_name": "Toán", "subject_code": "M1", "requirement_type": None}], ctx)
        self.assertEqual(ctx["REQUIREMENTS"][0]["type"], "")

    def test_extract_requirement_sub_non_list(self):
        ctx = {}
        _extract_requirement_sub({"not": "list"}, ctx)
        self.assertEqual(ctx, {})

    def test_extract_objectives_sub_empty_plos(self):
        ctx = {}
        _extract_objectives_sub([{"content": "M1", "programme_learning_outcomes": []}], ctx)
        self.assertEqual(ctx["COURSE_OBJECTIVES"][0]["plos"], "")

    def test_extract_objectives_sub_none(self):
        ctx = {}
        _extract_objectives_sub(None, ctx)
        self.assertEqual(ctx, {})

    def test_extract_clos_sub_empty_clos(self):
        ctx = {}
        _extract_clos_sub([{"content": "CO1", "clos": []}], ctx)
        self.assertEqual(ctx.get("CLOS", []), [])

    def test_extract_clos_sub_invalid_type(self):
        ctx = {}
        _extract_clos_sub("invalid", ctx)
        self.assertEqual(ctx, {})

    def test_extract_materials_sub_missing_fields(self):
        ctx = {}
        _extract_materials_sub([{"name": "Sách tham khảo", "author": None, "year": None}], ctx)
        self.assertNotIn("None", str(ctx))

    def test_extract_assessments_sub_empty_methods(self):
        ctx = {}
        _extract_assessments_sub([{"type_assessment": {"name": "Cuối kỳ"}, "methods": []}], ctx)
        self.assertIsInstance(ctx, dict)

    def test_extract_assessments_sub_none(self):
        ctx = {}
        _extract_assessments_sub(None, ctx)
        self.assertEqual(ctx, {})

    def test_format_schedule_empty_inputs(self):
        self.assertEqual(_format_schedule_clos([]), "")
        self.assertEqual(_format_schedule_assessments([]), "")
        self.assertEqual(_format_schedule_materials([]), "")

    def test_extract_schedule_empty_list(self):
        ctx = {}
        _extract_schedule_sub([], ctx)
        self.assertIsInstance(ctx, dict)

    def test_extract_reference_unknown_code_safe(self):
        ctx = {}
        _extract_reference_sub({"type": "reference", "code": "unknown_ref_code", "reference_data": {}}, ctx)
        self.assertEqual(ctx, {})

    def test_build_data_context_empty_sections(self):
        ctx = _build_data_context({"main_sections": []})
        self.assertEqual(ctx.get("SYLLABUS_NAME"), "")
        self.assertEqual(ctx.get("STATUS"), "")

    def test_build_data_context_section_missing_subs(self):
        ctx = _build_data_context({"main_sections": [{"name": "M1"}]})
        self.assertEqual(ctx.get("SYLLABUS_NAME"), "")

    def test_call_method_safely_catches_exception(self):
        def needs_arg(x):
            return x

        self.assertIsNone(SyllabusDataMapper({})._call_method_safely(needs_arg))

    def test_build_empty_dict_returns_empty(self):
        ctx = SyllabusDataMapper({}).build()
        self.assertIsInstance(ctx, dict)
        self.assertEqual(ctx.get("CREDIT_TOTAL", "0"), "0")



class ActivityUtilsExtendedNegativeTestCase(TestCase):

    def test_classify_unknown_fallback(self):
        res = classify_activity_category("Hoạt động ngoại khóa", "")
        self.assertIsInstance(res, str)

    def test_normalize_dedupes_and_skips_blank(self):
        res = normalize_activity_types_config(
            [{"id": 1, "name": "Offline"}, {"id": 2, "name": "Online"}, {"id": 3, "name": "   "}]
        )
        self.assertEqual(len(res), 2)
        self.assertTrue(all(item["name"].strip() for item in res))

    def test_normalize_none_or_string_returns_empty(self):
        self.assertEqual(normalize_activity_types_config(None), [])
        self.assertEqual(normalize_activity_types_config("not-a-list"), [])

    def test_normalize_skips_non_dict_elements(self):
        self.assertEqual(normalize_activity_types_config([123, None, "abc"]), [])

    def test_default_schedule_activities_count(self):
        self.assertEqual(len(get_default_schedule_activities()), 3)

    def test_resolve_none_falls_back_default(self):
        self.assertEqual(len(resolve_template_schedule_activities(None, None)), 3)

    def test_resolve_empty_list_falls_back_default(self):
        self.assertEqual(len(resolve_template_schedule_activities(None, {"activity_types": []})), 3)

    def test_build_specs_empty_falls_back_default(self):
        self.assertEqual(len(build_schedule_activity_specs([])), 3)

    def test_extract_session_activity_fallback_category(self):
        item = {"session_activities": [{"name": "Hoạt động trực tuyến", "content": "Video", "hours": 2}]}
        content, hours = extract_session_activity(item, "Trực tuyến mới", "online")
        self.assertIn("Video", content)
        self.assertAlmostEqual(float(hours), 2.0)

    def test_extract_session_activity_empty_item(self):
        content, hours = extract_session_activity({}, "Offline", "offline")
        self.assertEqual(content, "")
        self.assertEqual(float(hours), 0.0)

