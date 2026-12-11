from handlers.docx_renderer.credit_manager import CreditInlineTextStrategy, CreditManager
from handlers.docx_renderer.lecturer_manager import LecturerManager, LecturerTextStrategy
import io
import zipfile
from types import SimpleNamespace

from docx import Document
from django.test import TestCase

from handlers.base import ReferenceRenderer, SelectionRenderer, TableRenderer, TextRenderer
from handlers.docx_renderer.credit_manager import CreditManager
from handlers.docx_renderer.lecturer_manager import LecturerManager
from handlers.renderer import MasterTemplateRenderer, SyllabusDocxRenderer, int_to_roman
from handlers.renderers.complex.objective_renderer import ObjectiveSubRenderer
from handlers.renderers.simple.credit_renderer import CreditSubRenderer
from handlers.renderers.simple.lecturer_renderer import LecturerSubRenderer
from handlers.table_renderer import render_dynamic_tables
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


class IsolatedSubRenderersAndManagersPositiveTestCase(TestCase):
    """Kiểm thử đơn vị độc lập cho Objective/Lecturer/Credit SubRenderer và Managers."""

    def test_objective_sub_renderer_creates_and_populates_existing_table(self):
        renderer = ObjectiveSubRenderer()
        sub = {
            "type": "reference",
            "code": "objective_outcomes",
            "reference_data": [
                {"content": "Nắm vững kiến thức", "programme_learning_outcomes": [{"name": "PLO1"}, {"name": "PLO2"}]}
            ],
        }
        self.assertTrue(renderer.can_render(sub))

        doc_new = Document()
        renderer.render(doc_new, sub, {})
        self.assertEqual(len(doc_new.tables), 1)
        self.assertEqual(doc_new.tables[0].rows[1].cells[0].text, "CO1")
        self.assertEqual(doc_new.tables[0].rows[1].cells[2].text, "PLO1 PLO2")

        doc_existing = Document()
        tbl = doc_existing.add_table(rows=1, cols=3)
        tbl.rows[0].cells[0].text = "Mục tiêu môn học"
        tbl.rows[0].cells[2].text = "PLO"
        renderer.render(doc_existing, sub, {})
        self.assertEqual(len(doc_existing.tables), 1)
        self.assertEqual(doc_existing.tables[0].rows[1].cells[0].text, "CO1")

    def test_lecturer_sub_renderer_paragraphs_table_and_fallback(self):
        renderer = LecturerSubRenderer()
        sub = {
            "type": "reference",
            "code": "lecturer_info",
            "reference_data": {
                "first_name": "Nam",
                "last_name": "Nguyễn",
                "email": "nam@ou.edu.vn",
                "room": "A101",
                "faculty": "Khoa CNTT",
            },
        }
        self.assertTrue(renderer.can_render(sub))

        doc_para = Document()
        doc_para.add_paragraph("Khoa/Bộ môn:")
        doc_para.add_paragraph("Giảng viên:")
        doc_para.add_paragraph("Địa chỉ email:")
        doc_para.add_paragraph("Phòng làm việc:")
        renderer.render(doc_para, sub, {})
        self.assertIn("Khoa CNTT", doc_para.paragraphs[0].text)
        self.assertIn("Nguyễn Nam", doc_para.paragraphs[1].text)

        doc_tbl = Document()
        t = doc_tbl.add_table(rows=2, cols=2)
        t.rows[0].cells[0].text = "Khoa/Bộ môn"
        t.rows[1].cells[0].text = "Email"
        renderer.render(doc_tbl, sub, {})
        self.assertEqual(t.rows[0].cells[1].text, "Khoa CNTT")
        self.assertEqual(t.rows[1].cells[1].text, "nam@ou.edu.vn")

        doc_empty = Document()
        renderer.render(doc_empty, sub, {})
        self.assertEqual(len(doc_empty.paragraphs), 4)

    def test_credit_sub_renderer_creates_and_reuses_table(self):
        renderer = CreditSubRenderer()
        sub = {
            "type": "reference",
            "code": "credit",
            "reference_data": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60},
        }
        self.assertTrue(renderer.can_render(sub))

        doc_new = Document()
        renderer.render(doc_new, sub, {})
        self.assertEqual(len(doc_new.tables), 1)
        self.assertEqual([c.text for c in doc_new.tables[0].rows[1].cells], ["4", "3", "1", "60"])

        doc_existing = Document()
        t = doc_existing.add_table(rows=2, cols=4)
        t.rows[0].cells[0].text = "Tổng số"
        renderer.render(doc_existing, sub, {})
        self.assertEqual(len(doc_existing.tables), 1)
        self.assertEqual(t.rows[1].cells[0].text, "4")

    def test_credit_and_lecturer_managers_switch_strategies(self):
        doc = Document()
        credit_sub = {"reference_data": {"number_theory": 2, "number_practice": 1, "hour_self_study": 45}}
        block_inline = SimpleNamespace(config={"display_type": "TEXT", "text_format": "INLINE"})
        paras_inline, tbls_inline = CreditManager.render(doc, block_inline, credit_sub, [], [])
        self.assertEqual(len(tbls_inline), 0)
        self.assertIn("3 tín chỉ", paras_inline[0].text)

        block_bullet = SimpleNamespace(config={"display_type": "TEXT", "text_format": "BULLET"})
        paras_bullet, _ = CreditManager.render(doc, block_bullet, credit_sub, [], [])
        self.assertGreaterEqual(len(paras_bullet), 4)

        lec_sub = {"reference_data": {"first_name": "An", "last_name": "Lê", "email": "a@ou.edu.vn", "room": "B1", "faculty": "CNTT"}}
        lec_tbl_block = SimpleNamespace(config={"display_type": "TABLE"})
        _, lec_tbls = LecturerManager.render(doc, lec_tbl_block, lec_sub, [], [])
        self.assertEqual(len(lec_tbls), 1)
        self.assertEqual(len(lec_tbls[0].rows), 4)

        lec_txt_block = SimpleNamespace(config={"display_type": "TEXT"})
        lec_paras, lec_no_tbls = LecturerManager.render(doc, lec_txt_block, lec_sub, [], [])
        self.assertEqual(len(lec_no_tbls), 0)
        self.assertEqual(len(lec_paras), 4)


class DynamicTableAndLegacyRenderersPositiveTestCase(TestCase):
    """Kiểm thử positive cho table_renderer.py, renderer.py và base.py."""

    def test_render_dynamic_tables_clones_rows_and_escapes_xml(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=2)
        tbl.rows[0].cells[0].text = "Tên"
        tbl.rows[0].cells[1].text = "Mã"
        tbl.rows[1].cells[0].text = "[[ROW.name]]"
        tbl.rows[1].cells[1].text = "[[ROW.code]]"

        render_dynamic_tables(
            doc,
            {"items": [{"name": "R&D <Lab>", "code": "01"}, {"name": "AI", "code": "02"}]},
        )

        self.assertEqual(len(tbl.rows), 3)
        self.assertEqual(tbl.rows[1].cells[0].text, "R&D <Lab>")
        self.assertEqual(tbl.rows[2].cells[1].text, "02")

    def test_int_to_roman_and_master_template_tags(self):
        self.assertEqual(int_to_roman(1), "I")
        self.assertEqual(int_to_roman(4), "IV")
        self.assertEqual(int_to_roman(9), "IX")
        self.assertEqual(int_to_roman(14), "XIV")
        self.assertEqual(int_to_roman(1999), "MCMXCIX")

        tpl = TemplateSyllabus.objects.create(name="T_Tag", version="v1.0", is_active=False)
        tags = MasterTemplateRenderer.get_all_available_tags(template_id=tpl.id)
        self.assertEqual(tags, {"SCALAR": [], "TABLE_FIXED": [], "TABLE_DYNAMIC": []})

    def test_v1_syllabus_docx_renderer_and_base_renderers_smoke(self):
        faculty = Faculty.objects.create(name="Khoa CNTT")
        user = User.objects.create_user(
            username="lec_v1_pos", password="StrongPassword123!", first_name="Huy", last_name="Trần"
        )
        lecturer = Lecturer.objects.create(user=user, faculty=faculty, room="C102")
        credit = Credit.objects.create(number_theory=3, number_practice=1, hour_self_study=60)
        subject = Subject.objects.create(name="Kỹ thuật phần mềm", code="SE201", credit=credit)
        template = TemplateSyllabus.objects.create(name="T_V1", version="v1.0", is_active=False)
        syllabus = Syllabus.objects.create(
            name="Đề cương SE", subject=subject, faculty=faculty, lecturer=lecturer, template=template
        )
        ms = MainSection.objects.create(syllabus=syllabus, name="Thông tin chung", code="general", position=1)
        TextSubSection.objects.create(main_section=ms, name="Mô tả", code="desc", type="text", position=1, content="Chi tiết")
        grp = AttributeGroup.objects.create(name="Ngôn ngữ V1")
        val = AttributeValue.objects.create(attribute_group=grp, name_value="Tiếng Việt")
        sel = SelectionSubSection.objects.create(
            main_section=ms, name="Ngôn ngữ", code="lang", type="selection", position=2, attribute_group=grp
        )
        sel.selected_values.set([val])
        TableSubSection.objects.create(
            main_section=ms,
            name="Bảng mẫu",
            code="tbl_v1",
            type="table",
            position=3,
            data={"columns": [{"field": "c_1", "headerName": "Cột 1"}], "rows": [{"c_1": "Giá trị"}]},
        )
        ReferenceSubSection.objects.create(
            main_section=ms, name="Số tín chỉ", code="credit", type="reference", position=4
        )

        buf = SyllabusDocxRenderer(syllabus.id).render()
        self.assertIsInstance(buf, io.BytesIO)
        with zipfile.ZipFile(buf, "r") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("Chi tiết", xml)
            self.assertIn("Tiếng Việt", xml)
            self.assertIn("Giá trị", xml)


class SubRenderersAndLegacyExtendedPositiveTestCase(TestCase):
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

    def test_lecturer_render_table_info(self):
        doc = Document()
        sub = {
            "type": "reference",
            "code": "lecturer_info",
            "reference_data": {"faculty": "CNTT", "last_name": "Trần", "first_name": "Bình", "email": "b@ou.edu.vn", "room": "B202"},
        }
        LecturerSubRenderer().render(doc, sub, {})
        all_text = "\n".join(p.text for p in doc.paragraphs) + "\n".join(
            c.text for t in doc.tables for row in t.rows for c in row.cells
        )
        self.assertIn("Trần Bình", all_text)

    def test_credit_render_new_table(self):
        doc = Document()
        sub = {
            "type": "reference",
            "code": "credit",
            "reference_data": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60},
        }
        CreditSubRenderer().render(doc, sub, {})
        self.assertEqual(len(doc.tables), 1)
        row_texts = [c.text for c in doc.tables[0].rows[1].cells]
        self.assertEqual(row_texts, ["4", "3", "1", "60"])

    def test_credit_manager_table_keeps_tables(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=4)
        block = SimpleNamespace(config={"display_type": "TABLE"})
        _, out_tbls = CreditManager.render(doc, block, {"reference_data": {}}, [], [tbl])
        self.assertEqual(len(out_tbls), 1)

    def test_credit_manager_text_inline(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=4)
        block = SimpleNamespace(config={"display_type": "TEXT", "text_format": "INLINE"})
        sub = {"reference_data": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60}}
        paras, out_tbls = CreditManager.render(doc, block, sub, [], [tbl])
        self.assertEqual(len(out_tbls), 0)
        self.assertTrue(any("4" in p.text for p in paras))

    def test_credit_manager_text_bullet(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=4)
        block = SimpleNamespace(config={"display_type": "TEXT", "text_format": "BULLET"})
        sub = {"reference_data": {"number_theory": 3, "number_practice": 1, "hour_self_study": 60}}
        paras, out_tbls = CreditManager.render(doc, block, sub, [], [tbl])
        self.assertEqual(len(out_tbls), 0)
        self.assertGreaterEqual(len(paras), 3)

    def test_lecturer_manager_table_existing(self):
        doc = Document()
        tbl = doc.add_table(rows=4, cols=2)
        block = SimpleNamespace(config={"display_type": "TABLE"})
        _, out_tbls = LecturerManager.render(doc, block, {"reference_data": {}}, [], [tbl])
        self.assertEqual(len(out_tbls), 1)

    def test_render_dynamic_tables_expands_rows(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=2)
        tbl.rows[0].cells[0].text = "Name"
        tbl.rows[0].cells[1].text = "Code"
        tbl.rows[1].cells[0].text = "[[ROW.name]]"
        tbl.rows[1].cells[1].text = "[[ROW.code]]"
        render_dynamic_tables(doc, {"items": [{"name": "A", "code": "1"}, {"name": "B", "code": "2"}]})
        self.assertEqual(len(tbl.rows), 3)
        self.assertEqual(tbl.rows[1].cells[0].text, "A")
        self.assertEqual(tbl.rows[2].cells[1].text, "2")

    def test_render_dynamic_tables_escapes_xml(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=1)
        tbl.rows[0].cells[0].text = "Name"
        tbl.rows[1].cells[0].text = "[[ROW.name]]"
        render_dynamic_tables(doc, {"items": [{"name": "R&D <100>"}]})
        self.assertEqual(tbl.rows[1].cells[0].text, "R&D <100>")

    def test_int_to_roman_standard_values(self):
        self.assertEqual(int_to_roman(1), "I")
        self.assertEqual(int_to_roman(4), "IV")
        self.assertEqual(int_to_roman(9), "IX")
        self.assertEqual(int_to_roman(14), "XIV")
        self.assertEqual(int_to_roman(40), "XL")

    def test_text_renderer_renders_content(self):
        doc = Document()
        sub = TextSubSection.objects.create(
            main_section=self.main_sec, name="Mô tả", code="desc_l", type="text", position=1, content="Mô tả môn học"
        )
        TextRenderer(doc).render(sub, 1)
        self.assertTrue(any("Mô tả môn học" in p.text for p in doc.paragraphs))

    def test_selection_renderer_renders_selected_values(self):
        doc = Document()
        g = AttributeGroup.objects.create(name="Ngôn ngữ Leg")
        v1 = AttributeValue.objects.create(attribute_group=g, name_value="Tiếng Việt")
        v2 = AttributeValue.objects.create(attribute_group=g, name_value="Tiếng Anh")
        sub = SelectionSubSection.objects.create(
            main_section=self.main_sec, name="NN", code="lang_l", type="selection", position=2, attribute_group=g
        )
        sub.selected_values.set([v1, v2])
        SelectionRenderer(doc).render(sub, 2)
        joined = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("Tiếng Việt", joined)

    def test_table_renderer_creates_table(self):
        doc = Document()
        sub = TableSubSection.objects.create(
            main_section=self.main_sec,
            name="Bảng",
            code="tbl_l",
            type="table",
            position=3,
            data={"columns": [{"id": "c1", "name": "C1"}, {"id": "c2", "name": "C2"}], "rows": [{"c1": "V1", "c2": "V2"}]},
        )
        TableRenderer(doc).render(sub, 3)
        self.assertEqual(len(doc.tables), 1)

