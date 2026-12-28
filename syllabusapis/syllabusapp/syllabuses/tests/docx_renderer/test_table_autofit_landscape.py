from types import SimpleNamespace
from django.test import SimpleTestCase
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Mm

from handlers.docx_renderer.block_processor import BlockProcessor
from handlers.docx_renderer.table_manager import TableManager
from handlers.renderers.complex.schedule_renderer import ScheduleSubRenderer

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


class TableAutofitAndLandscapeTest(SimpleTestCase):
    def _build_4_activity_schedule_doc(self):
        doc = Document()
        BlockProcessor._add_landscape_section(doc)
        activity_specs = [
            {"id": 1, "name": "Tự học", "header_label": "Tự học/Self-study", "category": "self_study"},
            {"id": 2, "name": "Trực tiếp", "header_label": "Trực tiếp/FTF", "category": "offline"},
            {"id": 3, "name": "Trực tuyến", "header_label": "Trực tuyến/Online", "category": "online"},
            {"id": 4, "name": "Hoạt động ngoại khóa", "header_label": "Hoạt động ngoại khóa", "category": "other"},
        ]
        table = ScheduleSubRenderer._create_schedule_table(doc, "morning", activity_specs)
        ScheduleSubRenderer._apply_column_widths(table, activity_specs)
        return doc, table

    def test_14_col_schedule_table_fits_within_landscape_width(self):
        doc, table = self._build_4_activity_schedule_doc()
        custom_cols = [{"column_key": "custom_ts_001", "column_label": "Ghi chú GV", "default_value": "-"}]
        TableManager._append_schedule_custom_columns(table, custom_cols, syllabus=None, object_ids=None)

        printable_emu = BlockProcessor._get_current_printable_width(doc)
        TableManager._apply_column_width(
            table,
            table_code="teaching_sessions",
            is_landscape=True,
            printable_width=printable_emu,
        )

        self.assertEqual(len(table.columns), 14)
        tbl_pr = table._tbl.tblPr
        tbl_w = int(tbl_pr.find(f"{{{W_NS}}}tblW").get(f"{{{W_NS}}}w"))
        tbl_layout = tbl_pr.find(f"{{{W_NS}}}tblLayout").get(f"{{{W_NS}}}type")
        grid_cols = [
            int(gc.get(f"{{{W_NS}}}w"))
            for gc in table._tbl.find(f"{{{W_NS}}}tblGrid").findall(f"{{{W_NS}}}gridCol")
        ]
        max_dxa = int(printable_emu / 635) + 50

        self.assertEqual(tbl_layout, "fixed")
        self.assertEqual(len(grid_cols), 14)
        self.assertEqual(sum(grid_cols), tbl_w)
        self.assertLessEqual(tbl_w, max_dxa)

        cell_mar = tbl_pr.find(f"{{{W_NS}}}tblCellMar")
        self.assertIsNotNone(cell_mar)
        self.assertEqual(cell_mar.find(f"{{{W_NS}}}left").get(f"{{{W_NS}}}w"), "45")

    def test_merged_header_cell_width_matches_spanned_columns(self):
        doc, table = self._build_4_activity_schedule_doc()
        printable_emu = BlockProcessor._get_current_printable_width(doc)
        TableManager._apply_column_width(
            table,
            table_code="teaching_sessions",
            is_landscape=True,
            printable_width=printable_emu,
        )

        grid_cols = [
            int(gc.get(f"{{{W_NS}}}w"))
            for gc in table._tbl.find(f"{{{W_NS}}}tblGrid").findall(f"{{{W_NS}}}gridCol")
        ]
        first_tr = table._tbl.findall(f"{{{W_NS}}}tr")[0]
        tcs = first_tr.findall(f"{{{W_NS}}}tc")
        merged_tc = tcs[3]
        tc_w = int(merged_tc.find(f"{{{W_NS}}}tcPr").find(f"{{{W_NS}}}tcW").get(f"{{{W_NS}}}w"))
        self.assertEqual(tc_w, sum(grid_cols[3:11]))

    def test_page_orientation_resolution(self):
        sched_auto = SimpleNamespace(config={"page_orientation": "auto"})
        sched_portrait = SimpleNamespace(config={"page_orientation": "portrait"})
        normal_landscape = SimpleNamespace(config={"page_orientation": "landscape"})
        wide_auto = SimpleNamespace(config={"page_orientation": "auto"})

        self.assertTrue(BlockProcessor._should_use_landscape(sched_auto, "teaching_sessions", 11))
        self.assertFalse(BlockProcessor._should_use_landscape(sched_portrait, "teaching_sessions", 14))
        self.assertTrue(BlockProcessor._should_use_landscape(normal_landscape, "credit", 4))
        self.assertTrue(BlockProcessor._should_use_landscape(wide_auto, "custom_table", 10))
        self.assertFalse(BlockProcessor._should_use_landscape(wide_auto, "custom_table", 5))

    def test_custom_table_block_landscape_section_and_restore(self):
        doc = Document()
        schema = {
            "columns": [{"field": f"c_{i}", "headerName": f"Cột {i}"} for i in range(1, 13)],
            "rows": [{"id": "r1", **{f"c_{i}": f"v{i}" for i in range(1, 13)}}],
        }
        block = SimpleNamespace(
            code="custom_wide",
            name="Bảng rộng",
            template_id=None,
            style_config={},
            config={
                "code": "custom_wide",
                "page_orientation": "landscape",
                "table_schema": schema,
            },
        )
        BlockProcessor._render_table_block(
            doc, block, {}, {"custom_wide": {"table_schema": schema}}, {}
        )

        self.assertEqual(len(doc.sections), 3)
        self.assertEqual(doc.sections[1].orientation, WD_ORIENT.LANDSCAPE)
        self.assertEqual(doc.sections[2].orientation, WD_ORIENT.PORTRAIT)
        self.assertAlmostEqual(int(doc.sections[1].page_width), int(Mm(297)), delta=635)
