from types import SimpleNamespace

from django.test import SimpleTestCase
from docx import Document
from docx.enum.section import WD_ORIENT

from handlers.docx_renderer.block_processor import BlockProcessor
from handlers.docx_renderer.blocks.base_post_render_strategy import BasePostRenderStrategy
from handlers.docx_renderer.blocks.structured_block_renderer import BaseStructuredBlockRenderer


class _DummyPostStrategy(BasePostRenderStrategy):
    def render(self, doc, sub_section, new_paras, new_tables, custom_columns=None, syllabus=None, label_overrides=None):
        self._clear_previous_elements(new_paras, new_tables)
        paras = self._render_bullet_items(doc, [("Mục A", "Giá trị A")], list_bullet="dash")
        return paras, []


class StructuredBlockRendererTests(SimpleTestCase):
    def test_propagate_spacing_copies_missing_keys_only(self):
        title_style = {"space_before_pt": 10}
        content_style = {"space_before_pt": 4, "space_after_pt": 6, "line_spacing": 1.15}
        BaseStructuredBlockRenderer._propagate_spacing(title_style, content_style)
        self.assertEqual(title_style["space_before_pt"], 10)
        self.assertEqual(title_style["space_after_pt"], 6)
        self.assertEqual(title_style["line_spacing"], 1.15)

    def test_reference_block_renderer_renders_credit_and_restores_portrait(self):
        doc = Document()
        block = SimpleNamespace(
            code="credit",
            name="Số tín chỉ",
            block_type="reference",
            style_config={"title_style": {"bold": True}, "content_style": {"line_spacing": 1.15}},
            config={"code": "credit", "page_orientation": "landscape", "display_type": "TABLE"},
            xml_template="",
            template_id=None,
        )
        data_context = {
            "credit": {"number_theory": 3, "number_practice": 1, "hour_self_study": 90}
        }
        BlockProcessor._render_reference_block(
            doc, block, data_context, {}, block_layout={}, sub_position=6
        )
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(doc.sections[-1].orientation, WD_ORIENT.PORTRAIT)
        self.assertTrue(any("6. Số tín chỉ" in p.text for p in doc.paragraphs))

    def test_base_post_render_strategy_clears_previous_and_renders_bullets(self):
        doc = Document()
        old_p = doc.add_paragraph("Old")
        old_t = doc.add_table(rows=1, cols=1)
        strategy = _DummyPostStrategy()
        paras, tables = strategy.render(doc, {}, [old_p], [old_t])
        self.assertEqual(len(doc.tables), 0)
        self.assertEqual(len(tables), 0)
        self.assertEqual(len(paras), 1)
        self.assertIn("- Mục A: Giá trị A", paras[0].text)
