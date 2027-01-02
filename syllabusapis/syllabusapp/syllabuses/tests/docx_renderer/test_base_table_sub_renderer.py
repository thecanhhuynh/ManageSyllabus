from django.test import SimpleTestCase
from docx import Document

from handlers.docx_utils import (
    clear_table_data_rows,
    is_legend_table,
    is_matrix_table,
    merge_column_cells,
    resolve_bullet_prefix,
)
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class _DummyTableRenderer(BaseTableSubRenderer):
    supported_codes = {"dummy_table"}
    table_headers = ["Cột 1", "Cột 2"]

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "cột 1" in first_row_lower

    def _populate_rows(self, table, ref_data: list) -> None:
        self._clear_data_rows(table, keep_rows=1)
        for item in ref_data:
            row = table.add_row()
            row.cells[0].text = str(item["k"])
            row.cells[1].text = str(item["v"])


class BaseTableSubRendererTests(SimpleTestCase):
    def test_template_method_creates_reuses_and_populates_table(self):
        renderer = _DummyTableRenderer()
        self.assertTrue(renderer.can_render({"code": "DUMMY_TABLE"}))
        self.assertFalse(renderer.can_render({"code": "other"}))

        doc = Document()
        renderer.render(doc, {"code": "dummy_table", "reference_data": [{"k": "A", "v": "1"}]}, {})
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(len(doc.tables[0].rows), 2)
        self.assertEqual(doc.tables[0].rows[1].cells[0].text, "A")

        renderer.render(
            doc,
            {"code": "dummy_table", "reference_data": [{"k": "B", "v": "2"}, {"k": "C", "v": "3"}]},
            {},
        )
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(len(doc.tables[0].rows), 3)
        self.assertEqual(doc.tables[0].rows[2].cells[1].text, "3")

    def test_shared_docx_table_helpers(self):
        doc = Document()
        tbl = doc.add_table(rows=4, cols=3)
        tbl.rows[0].cells[0].text = "CLOs"
        tbl.rows[0].cells[1].text = "PLO.1"
        tbl.rows[0].cells[2].text = "PLO.2"
        self.assertTrue(is_matrix_table(tbl))
        self.assertFalse(is_legend_table(tbl))

        tbl.rows[1].cells[0].text = "CO1"
        tbl.rows[2].cells[0].text = "CO1"
        merged = merge_column_cells(tbl, 0, 1, 2)
        self.assertIsNotNone(merged)
        self.assertEqual(merged.text, "CO1")

        clear_table_data_rows(tbl, keep_rows=1)
        self.assertEqual(len(tbl.rows), 1)

        legend = doc.add_table(rows=1, cols=2)
        legend.rows[0].cells[0].text = "1: Không đáp ứng"
        self.assertTrue(is_legend_table(legend))

        self.assertEqual(resolve_bullet_prefix("dash", 1), "- ")
        self.assertEqual(resolve_bullet_prefix("alpha_lower", 3), "c. ")
        self.assertEqual(resolve_bullet_prefix("number", 2), "2. ")
        self.assertEqual(resolve_bullet_prefix("none", 1), "")
        self.assertEqual(resolve_bullet_prefix("bullet", 1), "• ")
