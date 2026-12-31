from types import SimpleNamespace
from unittest import TestCase
from docx import Document

from handlers.block_style_validator import validate_block_config, validate_block_layout, get_default_block_layout
from handlers.docx_renderer.block_processor import BlockProcessor
from handlers.docx_renderer.facade import ShellDocxRenderer
from handlers.docx_renderer.lecturer_manager import resolve_bullet_prefix
from handlers.docx_renderer.selection_manager import SelectionManager
from handlers.docx_renderer.style_manager import StyleManager
from handlers.docx_renderer.table.label_overrider import TableLabelOverrider
from handlers.docx_renderer.xml_helpers import _apply_paragraph_style, _apply_table_inner_h_border, _apply_table_pagination
from handlers.docx_utils import wtag
from handlers.header_footer.footer_signature_renderer import FooterSignatureRenderer
from handlers.header_footer.header_section_renderer import HeaderSectionRenderer
from handlers.header_footer.page_number_renderer import PageNumberRenderer
from handlers.header_footer_validator import validate_header_footer_config
from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
from handlers.renderers.complex.material_renderer import MaterialSubRenderer


class HcmouConfigFeaturesTest(TestCase):

    def test_1_label_overrider_word_boundary_and_skips_matrix(self):
        doc = Document()
        clo_tbl = doc.add_table(rows=2, cols=3)
        clo_tbl.rows[0].cells[0].text = "Mục tiêu (CO)"
        clo_tbl.rows[0].cells[1].text = "CĐR môn học (CLO)"
        clo_tbl.rows[0].cells[2].text = "Nội dung/Content"

        matrix_tbl = doc.add_table(rows=2, cols=3)
        matrix_tbl.rows[0].cells[0].text = "CLOs"
        matrix_tbl.rows[0].cells[1].text = "PLO.1"
        matrix_tbl.rows[0].cells[2].text = "PLO.2"

        overrides = {
            "course_learning_outcomes": {
                "col_co": "Mục tiêu môn học/Course objectives",
                "col_clo": "CĐR môn học (CLO)",
                "col_content": "Mô tả CĐR -Description",
            }
        }
        TableLabelOverrider.apply_grid_label_overrides(clo_tbl, "course_learning_outcomes", overrides)
        TableLabelOverrider.apply_grid_label_overrides(matrix_tbl, "course_learning_outcomes", overrides)

        self.assertEqual(clo_tbl.rows[0].cells[0].text, "Mục tiêu môn học/Course objectives")
        self.assertEqual(clo_tbl.rows[0].cells[1].text, "CĐR môn học (CLO)")
        self.assertEqual(clo_tbl.rows[0].cells[2].text, "Mô tả CĐR -Description")
        self.assertEqual(matrix_tbl.rows[0].cells[0].text, "CLOs")
        self.assertEqual(matrix_tbl.rows[0].cells[1].text, "PLO.1")
        self.assertEqual(matrix_tbl.rows[0].cells[2].text, "PLO.2")

    def test_2_table_cant_split_and_tbl_header(self):
        doc = Document()
        tbl = doc.add_table(rows=3, cols=2)
        _apply_table_pagination(tbl, header_row_count=1, prevent_row_split=True, repeat_table_header=True)

        for idx, row in enumerate(tbl.rows):
            tr_pr = row._tr.find(wtag("trPr"))
            self.assertIsNotNone(tr_pr)
            self.assertIsNotNone(tr_pr.find(wtag("cantSplit")))
            if idx == 0:
                self.assertIsNotNone(tr_pr.find(wtag("tblHeader")))
            else:
                self.assertIsNone(tr_pr.find(wtag("tblHeader")))

    def test_3_keep_with_next_and_indent_left(self):
        doc = Document()
        p = doc.add_paragraph("Heading")
        _apply_paragraph_style(p._p, {"keep_with_next": True, "indent_left": 24})
        p_pr = p._p.find(wtag("pPr"))
        self.assertIsNotNone(p_pr.find(wtag("keepNext")))
        ind = p_pr.find(wtag("ind"))
        self.assertIsNotNone(ind)
        self.assertEqual(ind.get(wtag("left")), "480")

    def test_4_appendix_box_hidden_when_empty_or_disabled(self):
        renderer = HeaderSectionRenderer()

        doc_empty = Document()
        renderer.render_appendix_box(doc_empty, {"appendix_text": ""})
        self.assertEqual(len(doc_empty.tables), 0)

        doc_off = Document()
        renderer.render_appendix_box(doc_off, {"show_appendix_box": False, "appendix_text": "Phụ lục 1"})
        self.assertEqual(len(doc_off.tables), 0)

        doc_legacy = Document()
        renderer.render_appendix_box(doc_legacy, {})
        self.assertEqual(len(doc_legacy.tables), 1)
        self.assertIn("Phụ lục 7-Appendix 7", doc_legacy.tables[0].rows[0].cells[1].text)

    def test_5_flexible_page_number_header_plain_hide_first(self):
        doc = Document()
        cfg = {
            "page_number": {
                "enabled": True,
                "position": "header",
                "alignment": "center",
                "format": "plain",
                "hide_on_first_page": True,
            }
        }
        PageNumberRenderer.render(doc, cfg)
        sec = doc.sections[0]
        self.assertTrue(sec.different_first_page_header_footer)
        header_xml = sec.header._element.xml
        self.assertIn("PAGE", header_xml)
        self.assertNotIn("NUMPAGES", header_xml)
        self.assertNotIn("Trang ", header_xml)

    def test_6_signature_border_styles(self):
        renderer = FooterSignatureRenderer()
        doc_none = Document()
        renderer.render_signature_table(doc_none, {"signature_border_style": "none", "signature_table": {"columns": []}})
        xml_none = doc_none.tables[0].rows[0].cells[0]._tc.xml
        self.assertIn('w:val="nil"', xml_none)

        doc_solid = Document()
        renderer.render_signature_table(doc_solid, {"signature_table": {"border_style": "solid", "columns": []}})
        xml_solid = doc_solid.tables[0].rows[0].cells[0]._tc.xml
        self.assertIn('w:val="single"', xml_solid)

    def test_7_selection_checkbox_horizontal_and_grid(self):
        block = SimpleNamespace(
            block_type="selection",
            code="teaching_methods",
            name="Phương thức giảng dạy",
            sub_section_id=None,
            style_config={},
            config={
                "code": "teaching_methods",
                "display_type": "CHECKBOX_HORIZONTAL",
                "checked_symbol": "x",
                "unchecked_symbol": "☐",
            },
        )
        self.assertTrue(SelectionManager.should_use_checkbox(block))
        doc = Document()
        sub_map = {
            "teaching_methods": {
                "selected_values": [{"name_value": "Trực tiếp/FTF"}],
            }
        }
        orig_loader = SelectionManager._load_group_options
        SelectionManager._load_group_options = staticmethod(
            lambda *args, **kwargs: ["Trực tiếp/FTF", "Trực tuyến/Online", "Kết hợp/Blended"]
        )
        try:
            SelectionManager.render(doc, block, {}, sub_map, {}, sub_position=3)
        finally:
            SelectionManager._load_group_options = orig_loader

        self.assertEqual(len(doc.tables), 1)
        row_texts = [c.text for c in doc.tables[0].rows[0].cells]
        self.assertIn("x   Trực tiếp/FTF", row_texts[0])
        self.assertIn("☐   Trực tuyến/Online", row_texts[1])

    def test_7b_selection_checkbox_respects_numbering_mode_none(self):
        block = SimpleNamespace(
            block_type="selection",
            code="teaching_methods",
            name="Phương thức giảng dạy",
            sub_section_id=None,
            style_config={},
            config={
                "code": "teaching_methods",
                "display_type": "CHECKBOX_HORIZONTAL",
                "numbering_mode": "none",
            },
        )
        doc = Document()
        sub_map = {"teaching_methods": {"selected_values": [{"name_value": "Trực tiếp/FTF"}]}}
        orig_loader = SelectionManager._load_group_options
        SelectionManager._load_group_options = staticmethod(
            lambda *args, **kwargs: ["Trực tiếp/FTF", "Trực tuyến/Online"]
        )
        try:
            SelectionManager.render(doc, block, {}, sub_map, {}, sub_position=4)
        finally:
            SelectionManager._load_group_options = orig_loader

        self.assertEqual(doc.paragraphs[0].text, "Phương thức giảng dạy:")

    def test_8_numbering_mode_none_does_not_increment_counter(self):
        b1 = SimpleNamespace(code="B1", config={"code": "subject_name_vi", "numbering_mode": "auto"})
        b2 = SimpleNamespace(code="B2", config={"code": "subject_code", "numbering_mode": "none"})
        b3 = SimpleNamespace(code="B3", config={"code": "english_title", "numbering_mode": "auto"})

        p1, c = ShellDocxRenderer._next_sub_position(b1, None, 0)
        p2, c = ShellDocxRenderer._next_sub_position(b2, None, c)
        p3, c = ShellDocxRenderer._next_sub_position(b3, None, c)
        self.assertEqual((p1, p2, p3, c), (1, None, 2, 2))

    def test_9_alpha_bullets_and_material_software_group(self):
        self.assertEqual(resolve_bullet_prefix("alpha_lower", 1), "a. ")
        self.assertEqual(resolve_bullet_prefix("alpha_lower", 4), "d. ")
        self.assertEqual(resolve_bullet_prefix("alpha_upper", 2), "B. ")

        doc = Document()
        renderer = MaterialSubRenderer()
        sub = {
            "code": "learning_material",
            "_block_config": {"list_bullet": "alpha_lower", "group_italic": True},
            "reference_data": [
                {"name": "Book 1", "type_material": {"name": "Giáo trình"}},
                {"name": "Ref 1", "type_material": {"name": "Tài liệu tham khảo"}},
                {"name": "JDK 22+", "type_material": {"name": "Phần mềm"}},
            ],
        }
        renderer.render(doc, sub, {})
        texts = [p.text for p in doc.paragraphs]
        self.assertTrue(any(t.startswith("a. Giáo trình") for t in texts))
        self.assertTrue(any(t.startswith("b. Tài liệu tham khảo") for t in texts))
        self.assertTrue(any(t.startswith("c. Phần mềm") for t in texts))
        self.assertTrue(doc.paragraphs[0].runs[0].italic)

    def test_10_matrix_widths_and_inner_h_dashed_border(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=4)
        CLOPLOMatrixSubRenderer._apply_column_widths(tbl, matrix_column_widths="1.5 2.0")
        _apply_table_inner_h_border(tbl, "dashed")

        self.assertIn('w:val="dashed"', tbl._tbl.xml)
        self.assertEqual(CLOPLOMatrixSubRenderer._parse_matrix_widths_cm("1.5 2.0", 4), [1.5, 2.0, 2.0, 2.0])

    def test_11_intro_text_and_table_header_bold_override(self):
        doc = Document()
        BlockProcessor._render_intro_text(
            doc,
            {"intro_text": "Học xong môn học này, người học có khả năng"},
            {"font_name": "Times New Roman", "font_size_pt": 13},
            {},
        )
        self.assertEqual(doc.paragraphs[0].text, "Học xong môn học này, người học có khả năng")
        self.assertIsNotNone(doc.paragraphs[0]._p.find(wtag("pPr")).find(wtag("keepNext")))

        tbl = doc.add_table(rows=2, cols=4)
        tbl.rows[0].cells[0].text = "Tổng số/Total"
        tbl.rows[0].cells[1].text = "Lý thuyết/Theory"
        tbl.rows[0].cells[2].text = "Thực hành/Practice"
        tbl.rows[0].cells[3].text = "Số giờ tự học/Self-study"
        tbl.rows[1].cells[0].text = "3"
        tbl.rows[1].cells[1].text = "2"
        tbl.rows[1].cells[2].text = "1"
        tbl.rows[1].cells[3].text = "90"
        fake_block = SimpleNamespace(
            code="credit",
            style_config={"content_style": {"font_name": "Times New Roman", "font_size_pt": 12}},
            config={"code": "credit", "table_header_bold": False},
        )
        StyleManager._format_single_table(tbl, fake_block, get_default_block_layout())
        r_pr = tbl.rows[0].cells[0].paragraphs[0].runs[0]._r.find(wtag("rPr"))
        b_el = r_pr.find(wtag("b"))
        self.assertIsNotNone(b_el)
        self.assertEqual(b_el.get(wtag("val")), "0")

    def test_12_validators_accept_new_and_reject_invalid(self):
        self.assertIsNone(validate_block_layout(get_default_block_layout()))
        self.assertIsNone(
            validate_block_config(
                {
                    "display_type": "CHECKBOX_GRID_2COL",
                    "numbering_mode": "none",
                    "indent_left": 18,
                    "list_bullet": "alpha_lower",
                    "inner_h_border_style": "dashed",
                    "table_header_bold": False,
                    "prevent_row_split": True,
                    "repeat_table_header": True,
                }
            )
        )
        self.assertIsNotNone(validate_block_config({"numbering_mode": "invalid"}))
        self.assertIsNotNone(validate_block_config({"inner_h_border_style": "double"}))
        ok, _ = validate_header_footer_config(
            {
                "header": {"show_appendix_box": False},
                "footer": {
                    "date_line": {"text": "TP.HCM, ngày {DD} tháng {MM} năm {YYYY}"},
                    "signature_border_style": "none",
                    "page_number": {
                        "enabled": True,
                        "position": "header",
                        "alignment": "center",
                        "format": "plain",
                        "hide_on_first_page": True,
                    },
                },
            }
        )
        self.assertTrue(ok)
        bad_ok, _ = validate_header_footer_config({"footer": {"signature_border_style": "wavy"}})
        self.assertFalse(bad_ok)
