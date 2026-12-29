import io
import zipfile
from types import SimpleNamespace

from docx import Document
from django.test import TestCase

from handlers.docx_renderer.credit_manager import CreditInlineTextStrategy
from handlers.docx_renderer.lecturer_manager import LecturerManager
from handlers.renderer import SyllabusDocxRenderer, int_to_roman
from handlers.renderers.complex.objective_renderer import ObjectiveSubRenderer
from handlers.renderers.simple.credit_renderer import CreditSubRenderer
from handlers.renderers.simple.lecturer_renderer import LecturerSubRenderer
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    MainSection,
    Subject,
    Syllabus,
    TemplateSyllabus,
    User,
)


class SubRenderersAndLegacyNegativeTestCase(TestCase):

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

    def test_int_to_roman_zero(self):
        self.assertEqual(int_to_roman(0), "")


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

    def test_int_to_roman_boundaries(self):
        self.assertEqual(int_to_roman(0), "")
        self.assertEqual(int_to_roman(10), "X")
        self.assertEqual(int_to_roman(20), "XX")
        self.assertEqual(int_to_roman(1999), "MCMXCIX")

    def test_syllabus_docx_renderer_empty_syllabus(self):
        empty_syl = Syllabus.objects.create(
            name="Empty Syl", subject=self.subject, lecturer=self.lecturer, faculty=self.faculty, template=self.tpl
        )
        buf = SyllabusDocxRenderer(empty_syl.id).render()
        self.assertIsInstance(buf, io.BytesIO)
        with zipfile.ZipFile(buf) as zf:
            self.assertIn("word/document.xml", zf.namelist())

