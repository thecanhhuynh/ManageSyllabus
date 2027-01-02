from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from lxml import etree

from handlers.docx_renderer.block_processor import BlockProcessor
from handlers.docx_renderer.facade import ShellDocxRenderer
from handlers.docx_renderer.selection_manager import SelectionManager
from handlers.docx_renderer.style_manager import StyleManager
from handlers.docx_utils import wtag
from handlers.preview_builder import PreviewBuilder
from handlers.renderers.complex.assessment_renderer import AssessmentSubRenderer
from handlers.renderers.complex.clo_plo_matrix_renderer import CLOPLOMatrixSubRenderer
from handlers.renderers.complex.schedule.header_builder import ScheduleHeaderBuilder
from handlers.renderers.complex.schedule.schedule_helpers import build_schedule_col_twips
from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer
from services.cache.docx_cache_service import DocxCacheService
from syllabuses.views.syllabus_views import ExportSyllabusDocxView
from syllabuses.views.template_views import TemplateSyllabusView


class UnifiedRendererAndSixFixesTest(TestCase):

    def test_cache_keys_include_version_and_invalidate_on_bump(self):
        fake_tpl = SimpleNamespace(id=33, name="Mẫu", block_layout={}, layout_published_at="2026-12-31")
        fake_syl = SimpleNamespace(id=82, revision=5)
        fake_blk = SimpleNamespace(
            id=10,
            template_id=33,
            template=fake_tpl,
            name="Mục",
            position=1,
            xml_template="",
            style_config={},
            config={},
        )

        k_docx = DocxCacheService.build_export_key(fake_syl, fake_tpl)
        k_pdf = DocxCacheService.build_pdf_export_key(fake_syl, fake_tpl)
        k_prev = DocxCacheService.build_preview_key(fake_tpl, fake_syl, {})
        k_inline = DocxCacheService.build_inline_preview_key(fake_blk, {}, [], None, False, {})

        for key in (k_docx, k_pdf, k_prev, k_inline):
            self.assertIn(f":{DocxCacheService.CACHE_VERSION}:", key)

        with patch.object(DocxCacheService, "CACHE_VERSION", "v999"):
            self.assertNotEqual(DocxCacheService.build_export_key(fake_syl, fake_tpl), k_docx)
            self.assertNotEqual(DocxCacheService.build_pdf_export_key(fake_syl, fake_tpl), k_pdf)
            self.assertNotEqual(DocxCacheService.build_preview_key(fake_tpl, fake_syl, {}), k_prev)

    def test_preview_and_export_share_unified_renderer_entrypoint(self):
        fake_tpl = SimpleNamespace(id=10, blocks=SimpleNamespace(filter=lambda **kw: SimpleNamespace(exists=lambda: True)))
        fake_syl = SimpleNamespace(id=99, template=fake_tpl)

        with patch.object(ShellDocxRenderer, "render_syllabus_docx", return_value="OK_IO") as mock_render:
            res_export = ExportSyllabusDocxView._render_docx(fake_syl)
            self.assertEqual(res_export, "OK_IO")
            mock_render.assert_called_once_with(template=fake_tpl, syllabus=fake_syl)

        with patch.object(ShellDocxRenderer, "load_full_syllabus", return_value=fake_syl) as mock_load:
            self.assertIs(ExportSyllabusDocxView._load_full_syllabus(99), fake_syl)
            self.assertIs(TemplateSyllabusView._resolve_preview_syllabus(fake_tpl, 99), fake_syl)
            self.assertEqual(mock_load.call_count, 2)

        with patch.object(ShellDocxRenderer, "_create_base_document", wraps=ShellDocxRenderer._create_base_document) as spy_base:
            blk = SimpleNamespace(
                id=1,
                template_id=None,
                template=None,
                code="BLOCK_001",
                name="Tên môn",
                block_type="text",
                xml_template="<w:p><w:r><w:t>Tên: {{VAL}}</w:t></w:r></w:p>",
                style_config={},
                config={"code": "subject_name"},
                position=1,
            )
            PreviewBuilder.build(blk, style_config={}, sub_position=1)
            spy_base.assert_called_once()

    def test_fix_1_selection_checkbox_unifies_symbols_and_fixed_grid(self):
        self.assertEqual(SelectionManager.normalize_symbol_pair("☑", "☐"), ("☑", "☐"))
        self.assertEqual(SelectionManager.normalize_symbol_pair("X", "□"), ("X", "□"))
        self.assertEqual(SelectionManager.normalize_symbol_pair("✓", "☐"), ("✓", "☐"))
        self.assertEqual(SelectionManager.normalize_symbol_pair("✅", "☐"), ("x", "☐"))

        block_h = SimpleNamespace(
            block_type="selection",
            code="lang",
            name="Ngôn ngữ",
            sub_section_id=None,
            style_config={},
            config={"code": "lang", "display_type": "CHECKBOX_HORIZONTAL", "checked_symbol": "X", "unchecked_symbol": "□"},
        )
        block_g = SimpleNamespace(
            block_type="selection",
            code="know",
            name="Kiến thức",
            sub_section_id=None,
            style_config={},
            config={"code": "know", "display_type": "CHECKBOX_GRID_2COL", "checked_symbol": "☑", "unchecked_symbol": "☐"},
        )
        doc = Document()
        opts5 = ["A", "B", "C", "D", "E"]
        orig_loader = SelectionManager._load_group_options
        SelectionManager._load_group_options = staticmethod(lambda *args, **kwargs: opts5)
        try:
            SelectionManager.render(doc, block_h, {}, {"lang": {"selected_values": [{"name_value": "A"}]}}, {}, sub_position=1)
            SelectionManager.render(doc, block_g, {}, {"know": {"selected_values": [{"name_value": "B"}]}}, {}, sub_position=2)
        finally:
            SelectionManager._load_group_options = orig_loader

        self.assertEqual(len(doc.tables), 2)
        self.assertIn(">X<", doc.tables[0]._tbl.xml)
        self.assertIn(">□<", doc.tables[0]._tbl.xml)
        self.assertIn(">☑<", doc.tables[1]._tbl.xml)
        self.assertIn(">☐<", doc.tables[1]._tbl.xml)
        self.assertIn("DejaVu Sans", doc.tables[1]._tbl.xml)
        for tbl in doc.tables:
            tbl_xml = tbl._tbl.xml
            self.assertIn('w:type="fixed"', tbl_xml)
            self.assertIn("w:cantSplit", tbl_xml)
            self.assertIn("w:tab", tbl_xml)

    def test_fix_2_schedule_group_headings_have_keep_next(self):
        doc = Document()
        renderer = ScheduleSubRenderer()
        sub = {
            "code": "teaching_sessions",
            "reference_data": [
                {
                    "schedule_group": {"id": 1, "name": "Lớp buổi sáng"},
                    "session_no": 1,
                    "content": "Chương 1",
                },
                {
                    "schedule_group": {"id": 2, "name": "Lớp buổi chiều"},
                    "session_no": 1,
                    "content": "Chương 1",
                },
            ],
        }
        renderer.render(doc, sub, {})
        group_paras = [p for p in doc.paragraphs if p.text.strip() in {"Lớp buổi sáng", "Lớp buổi chiều"}]
        self.assertEqual(len(group_paras), 2)
        for p in group_paras:
            p_pr = p._p.find(wtag("pPr"))
            self.assertIsNotNone(p_pr)
            self.assertIsNotNone(p_pr.find(wtag("keepNext")))

    def test_fix_3_assessment_group_keeps_rows_with_total_row(self):
        doc = Document()
        renderer = AssessmentSubRenderer()
        sub = {
            "code": "assessment_method",
            "reference_data": [
                {
                    "type_assessment": {"name": "Đánh giá cuối kỳ (Summative)"},
                    "assessment_methods": [
                        {"name": "Thi cuối kỳ", "time": "Cuối kỳ", "weight": 20},
                        {"name": "Báo cáo", "time": "Tuần 15", "weight": 30},
                    ],
                }
            ],
        }
        renderer.render(doc, sub, {})
        tbl = doc.tables[0]
        self.assertEqual(len(tbl.rows), 4)
        for r_idx in (1, 2):
            cell_p = tbl.rows[r_idx].cells[1].paragraphs[0]._p
            p_pr = cell_p.find(wtag("pPr"))
            self.assertIsNotNone(p_pr)
            self.assertIsNotNone(p_pr.find(wtag("keepNext")))
        total_p = tbl.rows[3].cells[1].paragraphs[0]._p
        total_p_pr = total_p.find(wtag("pPr"))
        self.assertTrue(total_p_pr is None or total_p_pr.find(wtag("keepNext")) is None)

    def test_fix_4_schedule_cdr_header_and_wider_assessment_column(self):
        doc = Document()
        tbl = ScheduleHeaderBuilder.create_schedule_table(doc, "Lớp A")
        self.assertIn("CĐR", tbl.cell(0, 2).text)
        self.assertNotIn("CDR", tbl.cell(0, 2).text)

        tbl.cell(0, 2).text = "CDR môn học\nCLOs"
        ScheduleHeaderBuilder.sync_activity_headers(tbl, [])
        self.assertIn("CĐR", tbl.cell(0, 2).text)
        self.assertNotIn("CDR", tbl.cell(0, 2).text)

        twips = build_schedule_col_twips([{"category": "self_study"}, {"category": "offline"}, {"category": "online"}])
        assess_twips = twips[-2]
        self.assertGreaterEqual(assess_twips, 1650)

    def test_fix_5_objective_heading_immediately_precedes_non_floating_co_table(self):
        doc = Document()
        decoy = doc.add_table(rows=2, cols=3)
        decoy.rows[0].cells[0].text = "Mục tiêu môn học"
        decoy.rows[0].cells[2].text = "PLO"

        block = SimpleNamespace(
            code="objective_outcomes",
            name="Mục tiêu môn học/Course objectives",
            block_type="reference",
            template_id=None,
            style_config={},
            config={"code": "objective_outcomes"},
        )
        sub_map = {
            "objective_outcomes": {
                "type": "reference",
                "code": "objective_outcomes",
                "reference_data": [{"content": "Hiểu nguyên lý", "programme_learning_outcomes": [{"name": "PLO2"}]}],
            }
        }
        BlockProcessor._render_block(doc, block, {}, {}, sub_map, custom_columns=[], sub_position=3)

        self.assertEqual(len(doc.tables), 2)
        co_tbl = doc.tables[1]
        prev_el = co_tbl._tbl.getprevious()
        self.assertIsNotNone(prev_el)
        self.assertTrue(prev_el.tag.endswith("p"))
        prev_text = "".join(t.text or "" for t in prev_el.findall(f".//{wtag('t')}"))
        self.assertIn("3.", prev_text)
        self.assertIn("Mục tiêu môn học", prev_text)
        self.assertIsNotNone(prev_el.find(wtag("pPr")).find(wtag("keepNext")))
        self.assertIn('w:sz="4"', co_tbl._tbl.xml)
        self.assertIn('w:color="000000"', co_tbl._tbl.xml)

        tbl_pr = co_tbl._tbl.tblPr
        etree.SubElement(tbl_pr, wtag("tblpPr"))
        StyleManager._ensure_inline_table(co_tbl)
        self.assertIsNone(tbl_pr.find(wtag("tblpPr")))

    def test_fix_6_matrix_legend_renders_vertical_order_1_to_5(self):
        doc = Document()
        legend_tbl = CLOPLOMatrixSubRenderer._ensure_matrix_legend(doc)
        self.assertEqual(len(legend_tbl.columns), 1)
        texts = [row.cells[0].text.strip() for row in legend_tbl.rows]
        self.assertEqual(
            texts,
            [
                "1: Không đáp ứng",
                "2: Ít đáp ứng",
                "3: Đáp ứng trung bình",
                "4: Đáp ứng nhiều",
                "5: Đáp ứng rất nhiều",
            ],
        )
        for idx in range(4):
            p_pr = legend_tbl.rows[idx].cells[0].paragraphs[0]._p.find(wtag("pPr"))
            self.assertIsNotNone(p_pr)
            self.assertIsNotNone(p_pr.find(wtag("keepNext")))

    def test_header_has_no_bold_divider_line_by_default(self):
        from handlers.header_footer.header_section_renderer import HeaderSectionRenderer

        doc = Document()
        HeaderSectionRenderer().render(doc, {"show_appendix_box": False})
        texts = [p.text for p in doc.paragraphs]
        self.assertFalse(any("____" in t for t in texts))
        self.assertEqual(len(doc.tables), 0)
        self.assertTrue(any("ĐỀ CƯƠNG MÔN HỌC" in t for t in texts))

    def test_header_thin_short_centered_divider_and_lecturer_tab_alignment(self):
        from handlers.header_footer.header_section_renderer import HeaderSectionRenderer
        from handlers.header_footer_validator import validate_header_footer_config
        from handlers.docx_renderer.lecturer_manager import LecturerManager

        hf_cfg = {
            "header": {
                "show_appendix_box": False,
                "divider_line": {
                    "enabled": True,
                    "width_percent": 38,
                    "size_pt": 0.5,
                    "space_before_pt": 2,
                    "space_after_pt": 12,
                },
            }
        }
        ok, err = validate_header_footer_config(hf_cfg)
        self.assertTrue(ok, err)

        doc = Document()
        HeaderSectionRenderer().render(doc, hf_cfg["header"])
        self.assertEqual(len(doc.tables), 1)
        div_xml = doc.tables[0]._tbl.xml
        self.assertIn('w:sz="4"', div_xml)
        self.assertIn('w:w="3546"', div_xml)

        lec_doc = Document()
        blk = SimpleNamespace(config={"display_type": "TEXT", "list_bullet": "alpha_lower", "label_bold": False})
        sub = {"reference_data": {"faculty": "CNTT", "first_name": "Trần", "last_name": "Thị", "email": "a@ou.edu.vn", "room": "P201"}}
        paras, _ = LecturerManager.render(lec_doc, blk, sub, [], [])
        self.assertEqual(len(paras), 4)
        self.assertTrue(paras[0].text.startswith("a. "))
        self.assertNotIn("w:ind", paras[0]._p.xml)

        lec_indented_doc = Document()
        blk_ind = SimpleNamespace(
            config={
                "display_type": "TEXT",
                "list_bullet": "alpha_lower",
                "list_indent_pt": 18,
                "label_bold": False,
            }
        )
        ind_paras, _ = LecturerManager.render(lec_indented_doc, blk_ind, sub, [], [])
        self.assertIn('w:left="360"', ind_paras[0]._p.xml)

    def test_preview_ast_serializes_indent_and_header_bold_override(self):
        block = SimpleNamespace(
            id=288,
            template_id=None,
            template=None,
            code="assessment_method",
            name="Đánh giá môn học",
            block_type="reference",
            xml_template="",
            style_config={"title_style": {"indent_left": 0}, "content_style": {}},
            config={"code": "assessment_method"},
            position=6,
        )
        res = PreviewBuilder.build(
            block,
            block_config={
                "code": "assessment_method",
                "indent_left": 20,
                "table_header_bold": False,
            },
            sub_position=6,
        )
        para = next(el for el in res["elements"] if el["type"] == "paragraph")
        tbl = next(el for el in res["elements"] if el["type"] == "table")
        self.assertEqual(para["indent_left_pt"], 20.0)
        self.assertEqual(tbl["indent_left_pt"], 20.0)
        self.assertNotIn("inner_h_border_style", tbl)
        self.assertFalse(tbl["rows"][0]["cells"][0]["bold"])

    def test_dynamic_table_overflow_rows_inherit_uniform_column_alignment(self):
        from handlers.block_style_validator import get_default_block_layout

        doc = Document()
        tbl = doc.add_table(rows=9, cols=5)
        for r_idx in range(9):
            for c_idx in range(5):
                tbl.rows[r_idx].cells[c_idx].text = f"R{r_idx}C{c_idx}"
        block = SimpleNamespace(
            code="assessment_method",
            style_config={"content_style": {"font_name": "Times New Roman", "font_size_pt": 12}},
            config={
                "code": "assessment_method",
                "cell_alignments": {
                    "1,4": "CENTER",
                    "2,4": "CENTER",
                    "3,4": "CENTER",
                    "4,4": "CENTER",
                    "5,4": "CENTER",
                    "6,4": "CENTER",
                },
            },
        )
        StyleManager._format_single_table(tbl, block, get_default_block_layout())
        for r_idx in range(1, 9):
            jc = tbl.rows[r_idx].cells[4].paragraphs[0]._p.find(f".//{wtag('jc')}")
            self.assertIsNotNone(jc, f"Row {r_idx} col 4 missing alignment")
            self.assertEqual(jc.get(wtag("val")), "center", f"Row {r_idx} col 4 should be center")

    def test_single_cell_or_last_row_alignment_does_not_leak_to_middle_overflow_rows(self):
        single_aligns = {"1,4": "RIGHT"}
        self.assertEqual(StyleManager._resolve_cell_align(single_aligns, 1, 4, 8, False, 1), "RIGHT")
        self.assertIsNone(StyleManager._resolve_cell_align(single_aligns, 7, 4, 8, False, 1))
        self.assertIsNone(StyleManager._resolve_cell_align(single_aligns, 8, 4, 8, False, 1))

        last_only_aligns = {"6,4": "RIGHT", "-1,4": "RIGHT"}
        self.assertIsNone(StyleManager._resolve_cell_align(last_only_aligns, 7, 4, 8, False, 1))
        self.assertEqual(StyleManager._resolve_cell_align(last_only_aligns, 8, 4, 8, False, 1), "RIGHT")

    def test_clo_order_mapping_used_in_schedule_and_assessment_never_leaks_db_id(self):
        from handlers.renderers.complex.clo_renderer import CLOSubRenderer
        from handlers.renderers.complex.schedule.schedule_helpers import format_schedule_clos

        groups = [
            {
                "id": 137,
                "position": 2,
                "clos": [
                    {"id": 168, "position": 2, "content": "CLO thứ 6"},
                    {"id": 167, "position": 1, "content": "CLO thứ 5"},
                ],
            },
            {
                "id": 136,
                "position": 1,
                "clos": [
                    {"id": 166, "position": 4, "content": "CLO thứ 4"},
                    {"id": 163, "position": 1, "content": "CLO thứ 1"},
                    {"id": 165, "position": 3, "content": "CLO thứ 3"},
                    {"id": 164, "position": 2, "content": "CLO thứ 2"},
                ],
            },
        ]
        clo_map = CLOSubRenderer.build_clo_index_map(groups)
        self.assertEqual(
            clo_map,
            {"163": 1, "164": 2, "165": 3, "166": 4, "167": 5, "168": 6},
        )

        sched_text = format_schedule_clos(
            [{"id": 168}, {"id": 165}, {"id": 166}],
            clo_index_map=clo_map,
        )
        self.assertEqual(sched_text, "CLO3\nCLO4\nCLO6")
        self.assertNotIn("165", sched_text)
        self.assertNotIn("168", sched_text)

        no_map_text = format_schedule_clos([{"id": 999}])
        self.assertNotIn("999", no_map_text)

        doc = Document()
        sub = {
            "code": "assessment_method",
            "reference_data": [
                {
                    "type_assessment": {"name": "Cuối kỳ"},
                    "assessment_methods": [
                        {
                            "name": "Báo cáo",
                            "time": "Theo lịch",
                            "weight": 50,
                            "course_learning_outcomes": [
                                {"id": 167, "position": 1},
                                {"id": 163, "position": 1},
                                {"id": 165, "position": 3},
                            ],
                        }
                    ],
                }
            ],
        }
        AssessmentSubRenderer().render(doc, sub, {"_clo_index_map": clo_map})
        self.assertEqual(doc.tables[0].rows[1].cells[3].text.strip(), "CLO1, CLO3, CLO5")

    def test_selection_checkbox_preserves_full_content_style_on_text_run(self):
        from handlers.docx_renderer.selection_manager import SelectionManager

        doc = Document()
        block = SimpleNamespace(
            code="knowledge_block",
            name="Thuộc thành phần kiến thức",
            block_type="selection",
            sub_section_id=None,
            config={"code": "knowledge_block", "display_type": "CHECKBOX_GRID_2COL"},
            style_config={
                "title_style": {},
                "content_style": {
                    "font_name": "Times New Roman",
                    "font_size_pt": 14,
                    "bold": True,
                    "italic": True,
                    "underline": True,
                    "color": "#1D4ED8",
                    "line_spacing": 1.5,
                    "space_before_pt": 6,
                    "space_after_pt": 4,
                    "alignment": "CENTER",
                },
            },
        )
        sub_map = {
            "knowledge_block": {
                "selected_values": [{"name_value": "Kiến thức ngành"}],
            }
        }
        SelectionManager.render(doc, block, {}, sub_map, {}, sub_position=5)
        cell_p = doc.tables[0].rows[0].cells[0].paragraphs[0]
        sym_xml = cell_p.runs[0]._r.xml
        txt_xml = cell_p.runs[1]._r.xml
        p_xml = cell_p._p.find(wtag("pPr")).xml

        self.assertIn('w:val="0"', sym_xml)
        self.assertNotIn("<w:u", sym_xml)
        self.assertIn('<w:b w:val="1"/>', txt_xml)
        self.assertIn('<w:i w:val="1"/>', txt_xml)
        self.assertIn('w:val="single"', txt_xml)
        self.assertIn('w:val="1D4ED8"', txt_xml)
        self.assertIn('w:val="28"', txt_xml)
        self.assertIn('w:line="360"', p_xml)
        self.assertIn('w:val="center"', p_xml)

    def test_indent_left_applies_to_table_checkbox_and_reference_list_content(self):
        from handlers.docx_renderer.selection_manager import SelectionManager

        table_block = SimpleNamespace(
            id=401,
            template_id=None,
            template=None,
            code="custom_tbl",
            name="Bảng đồng bộ",
            block_type="table",
            xml_template="",
            style_config={"title_style": {}, "content_style": {}},
            config={
                "code": "custom_tbl",
                "indent_left": 15,
                "table_schema": {
                    "columns": [{"field": "c1", "headerName": "Cột 1"}, {"field": "c2", "headerName": "Cột 2"}],
                    "rows": [{"c1": "A", "c2": "B"}],
                },
            },
            position=7,
        )
        tbl_preview = PreviewBuilder.build(table_block, block_config=table_block.config, sub_position=7)
        heading_el = next(el for el in tbl_preview["elements"] if el["type"] == "paragraph")
        table_el = next(el for el in tbl_preview["elements"] if el["type"] == "table")
        self.assertEqual(heading_el["indent_left_pt"], 15.0)
        self.assertEqual(table_el["indent_left_pt"], 15.0)
        self.assertEqual(table_el["rows"][1]["cells"][0]["paragraphs"][0]["indent_left_pt"], 0.0)

        doc = Document()
        sel_block = SimpleNamespace(
            code="teaching_methods",
            name="Phương thức giảng dạy",
            block_type="selection",
            sub_section_id=None,
            config={"code": "teaching_methods", "display_type": "CHECKBOX_HORIZONTAL", "indent_left": 12},
            style_config={"title_style": {}, "content_style": {}},
        )
        SelectionManager.render(
            doc,
            sel_block,
            {},
            {"teaching_methods": {"selected_values": [{"name_value": "Trực tiếp"}]}},
            {},
            sub_position=3,
        )
        tbl_ind = doc.tables[0]._tbl.tblPr.find(wtag("tblInd"))
        self.assertIsNotNone(tbl_ind)
        self.assertEqual(tbl_ind.get(wtag("w")), "240")

        list_block = SimpleNamespace(
            id=402,
            template_id=None,
            template=None,
            code="lecturer_info",
            name="Phụ trách môn học",
            block_type="reference",
            xml_template="",
            style_config={"title_style": {}, "content_style": {}},
            config={
                "code": "lecturer_info",
                "display_type": "TEXT",
                "list_bullet": "alpha_lower",
                "indent_left": 10,
                "list_indent_pt": 12,
            },
            position=7,
        )
        list_preview = PreviewBuilder.build(list_block, block_config=list_block.config, sub_position=7)
        list_paras = [el for el in list_preview["elements"] if el["type"] == "paragraph"]
        self.assertGreaterEqual(len(list_paras), 2)
        self.assertEqual(list_paras[0]["indent_left_pt"], 10.0)
        self.assertEqual(list_paras[1]["indent_left_pt"], 22.0)

    def test_selection_sync_strategy_skips_missing_attribute_group(self):
        from services.template.synchronize_service import SelectionSyncStrategy

        strategy = SelectionSyncStrategy()
        orphan_sub = SimpleNamespace(
            code="ORPHAN_SEL",
            type="selection",
            name="Mục mồ côi",
            position=1,
            templateselectionsubsection=SimpleNamespace(attribute_group_id=999999),
        )
        self.assertIsNone(strategy.create(main_sec=None, tpl_sub=orphan_sub))

    def test_credit_and_lecturer_text_mode_render_custom_fields_in_preview(self):
        credit_block = SimpleNamespace(
            id=410,
            template_id=None,
            template=None,
            code="credit",
            name="Số tín chỉ",
            block_type="reference",
            xml_template="",
            style_config={"title_style": {}, "content_style": {}},
            config={"code": "credit", "display_type": "TEXT", "text_format": "BULLET", "list_bullet": "bullet"},
            position=6,
        )
        credit_preview = PreviewBuilder.build(
            credit_block,
            block_config=credit_block.config,
            custom_columns=[
                {"column_key": "custom_credit_001", "column_label": "Bài tập lớn", "default_value": ""},
                {"column_key": "custom_credit_002", "column_label": "Ghi chú", "default_value": "Bắt buộc"},
            ],
            sub_position=6,
        )
        credit_texts = [
            "".join(r["text"] for r in el.get("runs", []))
            for el in credit_preview["elements"]
            if el["type"] == "paragraph"
        ]
        self.assertTrue(any("Bài tập lớn: -" in t for t in credit_texts))
        self.assertTrue(any("Ghi chú: Bắt buộc" in t for t in credit_texts))

        lec_block = SimpleNamespace(
            id=411,
            template_id=None,
            template=None,
            code="lecturer_info",
            name="Phụ trách môn học",
            block_type="reference",
            xml_template="",
            style_config={"title_style": {}, "content_style": {}},
            config={"code": "lecturer_info", "display_type": "TEXT", "list_bullet": "alpha_lower"},
            position=7,
        )
        lec_preview = PreviewBuilder.build(
            lec_block,
            block_config=lec_block.config,
            custom_columns=[
                {"column_key": "custom_lecturer_001", "column_label": "Số điện thoại", "default_value": ""},
            ],
            sub_position=7,
        )
        lec_texts = [
            "".join(r["text"] for r in el.get("runs", []))
            for el in lec_preview["elements"]
            if el["type"] == "paragraph"
        ]
        self.assertTrue(any("e." in t and "Số điện thoại: -" in t for t in lec_texts))
