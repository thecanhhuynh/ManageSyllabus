from docx import Document

from handlers.docx_utils import ReferenceCode, merge_column_cells
from handlers.renderers.base_table_sub_renderer import BaseTableSubRenderer


class CLOSubRenderer(BaseTableSubRenderer):
    supported_codes = {ReferenceCode.COURSE_LEARNING_OUTCOMES}
    table_headers = ["Mục tiêu (CO)", "CĐR môn học (CLO)", "Nội dung/Content"]

    @staticmethod
    def _sort_key(item: dict, fallback_idx: int) -> tuple[int, int]:
        pos = item.get("position")
        if isinstance(pos, int):
            return (pos, fallback_idx)
        try:
            return (int(pos), fallback_idx)
        except (TypeError, ValueError):
            return (fallback_idx + 1, fallback_idx)

    @classmethod
    def normalize_ordered_groups(cls, groups: list | None) -> list[dict]:
        if not isinstance(groups, list):
            return []
        indexed_groups = [
            (cls._sort_key(g, idx), g)
            for idx, g in enumerate(groups)
            if isinstance(g, dict)
        ]
        indexed_groups.sort(key=lambda pair: pair[0])
        ordered = []
        for _, group in indexed_groups:
            raw_clos = group.get("clos") or []
            indexed_clos = [
                (cls._sort_key(c, c_idx), c)
                for c_idx, c in enumerate(raw_clos)
                if isinstance(c, dict)
            ]
            indexed_clos.sort(key=lambda pair: pair[0])
            ordered.append({**group, "clos": [c for _, c in indexed_clos]})
        return ordered

    @classmethod
    def build_clo_index_map(cls, groups: list | None) -> dict[str, int]:
        ordered = cls.normalize_ordered_groups(groups)
        mapping: dict[str, int] = {}
        clo_counter = 1
        for group in ordered:
            for clo in group.get("clos") or []:
                clo_id = clo.get("id")
                if clo_id is not None:
                    mapping[str(clo_id)] = clo_counter
                clo_counter += 1
        return mapping

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        ref_data = sub_section.get("reference_data") if isinstance(sub_section, dict) else None
        if isinstance(context, dict) and isinstance(ref_data, list):
            context["_clo_index_map"] = self.build_clo_index_map(ref_data)
        super().render(doc, sub_section, context)

    def _matches_table_header(self, first_row_lower: str) -> bool:
        return "cđr môn học" in first_row_lower or "cđr môn học (clo)" in first_row_lower

    def _populate_rows(self, table, ref_data: list) -> None:
        ordered_groups = self.normalize_ordered_groups(ref_data)
        self._clear_data_rows(table, keep_rows=1)
        clo_counter = 1
        for co_idx, group in enumerate(ordered_groups, start=1):
            for clo in (group.get("clos") or []):
                row = table.add_row()
                row.cells[0].text = f"CO{co_idx}"
                row.cells[1].text = f"CLO{clo_counter}"
                row.cells[2].text = (clo.get("content") or "").strip()
                clo_counter += 1

        self._merge_co_column(table, ordered_groups)

    @staticmethod
    def _merge_co_column(table, groups: list) -> None:
        row_idx = 1
        for group in groups:
            num_clos = len(group.get("clos") or [])
            if num_clos > 1:
                merge_column_cells(table, 0, row_idx, row_idx + num_clos - 1)
            row_idx += num_clos
