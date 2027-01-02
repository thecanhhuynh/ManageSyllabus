from django.test import SimpleTestCase
from docx import Document

from handlers.renderers.complex.schedule.schedule_helpers import (
    build_schedule_col_twips,
    detect_schedule_header_count,
    flatten_schedule_items,
    format_schedule_assessments,
    format_schedule_clos,
    format_schedule_materials,
    has_schedule_total_row,
)


class ScheduleHelpersTests(SimpleTestCase):
    def test_flatten_schedule_items_expands_groups_and_preserves_flat_rows(self):
        raw = [
            {
                "schedule_group": {"id": 1, "name": "Lý thuyết"},
                "teaching_sessions": [{"session_no": 1}, {"session_no": 2}],
            },
            {"session_no": 3, "content": "Ôn tập"},
        ]
        result = flatten_schedule_items(raw)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["schedule_group"]["name"], "Lý thuyết")
        self.assertEqual(result[2]["session_no"], 3)

    def test_format_clos_assessments_and_materials(self):
        self.assertEqual(format_schedule_clos([{"position": 1}, "CLO2"]), "1\nCLO2")
        self.assertEqual(format_schedule_assessments([{"name": "A1"}, "GK"]), "A1\nGK")
        index_map = {"id:5": 1, "name:giáo trình": 2}
        self.assertEqual(
            format_schedule_materials(
                [{"id": 5}, {"name": "Giáo trình"}, {"id": 5}],
                material_index_map=index_map,
            ),
            "[1][2]",
        )

    def test_detect_header_count_total_row_and_col_twips(self):
        doc = Document()
        tbl = doc.add_table(rows=5, cols=3)
        tbl.rows[3].cells[0].text = "(1)"
        tbl.rows[4].cells[0].text = "Tổng cộng"

        self.assertEqual(detect_schedule_header_count(tbl, default=1), 4)
        self.assertTrue(has_schedule_total_row(tbl, min_rows=2))

        twips = build_schedule_col_twips(
            [{"category": "offline"}, {"category": "online"}]
        )
        self.assertEqual(twips, [850, 2600, 900, 2000, 650, 1800, 650, 1300, 1300])
