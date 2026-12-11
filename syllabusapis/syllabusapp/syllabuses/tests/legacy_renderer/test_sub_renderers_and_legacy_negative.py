import io
import zipfile
from types import SimpleNamespace
from handlers.base import ReferenceRenderer, SelectionRenderer, TableRenderer, TextRenderer
from handlers.docx_renderer.credit_manager import CreditInlineTextStrategy, CreditManager
from handlers.docx_renderer.lecturer_manager import LecturerManager, LecturerTextStrategy
from handlers.renderer import MasterTemplateRenderer, SyllabusDocxRenderer, int_to_roman
from syllabuses.models import (
    AttributeGroup,
    AttributeValue,
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    ReferenceSubSection,
    SelectionSubSection,
    Subject,
    Syllabus,
    TableSubSection,
    TemplateSyllabus,
    TextSubSection,
    User,
)
from docx import Document
from django.test import TestCase

from handlers.renderer import MasterTemplateRenderer, int_to_roman
from handlers.renderers.complex.objective_renderer import ObjectiveSubRenderer
from handlers.renderers.simple.credit_renderer import CreditSubRenderer
from handlers.renderers.simple.lecturer_renderer import LecturerSubRenderer
from handlers.table_renderer import render_dynamic_tables


class SubRenderersAndLegacyNegativeTestCase(TestCase):
    """Kiểm thử negative & edge cho Objective/Lecturer/Credit SubRenderer và Legacy Renderers."""

    def test_sub_renderers_reject_non_matching_or_invalid_inputs(self):
        obj_r = ObjectiveSubRenderer()
        lec_r = LecturerSubRenderer()
        crd_r = CreditSubRenderer()

        self.assertFalse(obj_r.can_render("not-a-dict"))
        self.assertFalse(obj_r.can_render({"code": "credit"}))
        self.assertFalse(lec_r.can_render({"type": "text", "code": "lecturer_info"}))
        self.assertFalse(crd_r.can_render({"type": "text", "code": "credit"}))

        doc = Document()
        obj_r.render(doc, {"code": "objective_outcomes", "reference_data": []}, {})
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(len(doc.tables[0].rows), 1)

        doc2 = Document()
        lec_r.render(doc2, {"code": "lecturer_info", "reference_data": None}, {})
        crd_r.render(doc2, {"code": "credit", "reference_data": None}, {})
        self.assertEqual(len(doc2.tables), 0)
        self.assertEqual(len(doc2.paragraphs), 0)

    def test_credit_sub_renderer_handles_null_numeric_values(self):
        doc = Document()
        CreditSubRenderer().render(
            doc,
            {
                "type": "reference",
                "code": "credit",
                "reference_data": {"number_theory": None, "number_practice": 0, "hour_self_study": None},
            },
            {},
        )
        self.assertEqual([c.text for c in doc.tables[0].rows[1].cells], ["0", "0", "0", "0"])

    def test_render_dynamic_tables_handles_empty_list_and_non_template_table(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=2)
        tbl.rows[0].cells[0].text = "Cột 1"
        tbl.rows[1].cells[0].text = "Dữ liệu tĩnh"

        render_dynamic_tables(doc, {"items": []})
        self.assertEqual(len(tbl.rows), 2)
        self.assertEqual(tbl.rows[1].cells[0].text, "Dữ liệu tĩnh")

    def test_int_to_roman_zero_and_missing_template_file(self):
        self.assertEqual(int_to_roman(0), "")
        tags = MasterTemplateRenderer.get_all_available_tags(template_id=999999)
        self.assertEqual(tags, {"SCALAR": [], "TABLE_FIXED": [], "TABLE_DYNAMIC": []})
        with self.assertRaises(FileNotFoundError):
            MasterTemplateRenderer("/nonexistent/path/template.docx")


class SubRenderersAndLegacyExtendedNegativeTestCase(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa CNTT LegComplete")
        self.user = User.objects.create_user(
            username="lec_leg_cmp",
            password="StrongPassword123!",
            first_name="Bình",
            last_name="Trần",
            email="binh@ou.edu.vn",
            user_role="user",
        )
        self.lecturer = Lecturer.objects.create(user=self.user, faculty=self.faculty)
        self.credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=60)
        self.subject = Subject.objects.create(name="AI", code="AI101", credit=self.credit)
        self.tpl = TemplateSyllabus.objects.create(name="Tpl Leg", version="1.0")
        self.syllabus = Syllabus.objects.create(
            name="AI101 Syl",
            subject=self.subject,
            lecturer=self.lecturer,
            faculty=self.faculty,
            template=self.tpl,
        )
        self.main_sec = MainSection.objects.create(
            syllabus=self.syllabus, name="Thông tin", code="sec_1", position=1
        )

    def test_objective_can_render_true_and_false(self):
        r = ObjectiveSubRenderer()
        self.assertTrue(r.can_render({"type": "reference", "code": "objective_outcomes"}))
        self.assertFalse(r.can_render({"type": "text", "code": "subject_code"}))

    def test_objective_empty_reference_data_safe(self):
        doc = Document()
        ObjectiveSubRenderer().render(doc, {"type": "reference", "code": "objective_outcomes", "reference_data": []}, {})
        self.assertLessEqual(len(doc.tables), 1)
        if doc.tables:
            self.assertEqual(len(doc.tables[0].rows), 1)

    def test_lecturer_can_render_true_and_false(self):
        r = LecturerSubRenderer()
        self.assertTrue(r.can_render({"type": "reference", "code": "lecturer_info"}))
        self.assertFalse(r.can_render({"type": "reference", "code": "credit"}))

    def test_lecturer_render_empty_dict_safe(self):
        doc = Document()
        LecturerSubRenderer().render(doc, {"type": "reference", "code": "lecturer_info", "reference_data": {}}, {})
        self.assertIsNotNone(doc)

    def test_credit_can_render_true_and_false(self):
        r = CreditSubRenderer()
        self.assertTrue(r.can_render({"type": "reference", "code": "credit"}))
        self.assertFalse(r.can_render({"type": "reference", "code": "learning_material"}))

    def test_credit_render_none_values_zero(self):
        doc = Document()
        sub = {
            "type": "reference",
            "code": "credit",
            "reference_data": {"number_theory": None, "number_practice": 0, "hour_self_study": None},
        }
        CreditSubRenderer().render(doc, sub, {})
        self.assertEqual(doc.tables[0].rows[1].cells[0].text, "0")

    def test_credit_inline_extract_custom_items_empty(self):
        items = CreditInlineTextStrategy._extract_custom_items([], {}, None)
        self.assertEqual(items, [])

    def test_lecturer_manager_table_creates_when_missing(self):
        doc = Document()
        p = doc.add_paragraph("placeholder")
        block = SimpleNamespace(config={"display_type": "TABLE"})
        sub = {"reference_data": {"faculty": "CNTT", "last_name": "Trần", "first_name": "Bình", "email": "b@ou.edu.vn", "room": "B1"}}
        _, out_tbls = LecturerManager.render(doc, block, sub, [p], [])
        self.assertEqual(len(out_tbls), 1)

    def test_lecturer_text_strategy_empty_context(self):
        doc = Document()
        tbl = doc.add_table(rows=1, cols=2)
        block = SimpleNamespace(config={"display_type": "TEXT"})
        paras, _ = LecturerManager.render(doc, block, {"reference_data": {}}, [], [tbl])
        self.assertTrue(any("-" in p.text for p in paras))

    def test_render_dynamic_tables_empty_list(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=1)
        tbl.rows[0].cells[0].text = "Name"
        tbl.rows[1].cells[0].text = "[[ROW.name]]"
        render_dynamic_tables(doc, {"items": []})
        self.assertGreaterEqual(len(tbl.rows), 1)

    def test_render_dynamic_tables_no_placeholder_unchanged(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=1)
        tbl.rows[0].cells[0].text = "H"
        tbl.rows[1].cells[0].text = "Static"
        render_dynamic_tables(doc, {"items": [{"name": "A"}]})
        self.assertEqual(len(tbl.rows), 2)
        self.assertEqual(tbl.rows[1].cells[0].text, "Static")

    def test_int_to_roman_boundaries(self):
        self.assertEqual(int_to_roman(0), "")
        self.assertEqual(int_to_roman(10), "X")
        self.assertEqual(int_to_roman(20), "XX")
        self.assertEqual(int_to_roman(1999), "MCMXCIX")

    def test_master_template_tags_nonexistent_returns_empty(self):
        self.assertEqual(
            MasterTemplateRenderer.get_all_available_tags(99999),
            {"SCALAR": [], "TABLE_FIXED": [], "TABLE_DYNAMIC": []},
        )

    def test_syllabus_docx_renderer_empty_syllabus(self):
        empty_syl = Syllabus.objects.create(
            name="Empty Syl", subject=self.subject, lecturer=self.lecturer, faculty=self.faculty, template=self.tpl
        )
        buf = SyllabusDocxRenderer(empty_syl.id).render()
        self.assertIsInstance(buf, io.BytesIO)
        with zipfile.ZipFile(buf) as zf:
            self.assertIn("word/document.xml", zf.namelist())

