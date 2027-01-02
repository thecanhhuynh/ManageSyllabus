import docx.text.paragraph
from docx import Document

from handlers.activity_utils import (
    TEACHING_SESSIONS_CODE,
    build_schedule_activity_specs,
    extract_session_activity,
    resolve_template_schedule_activities,
)
from handlers.renderers.base_sub_renderer import BaseSubRenderer
from handlers.renderers.complex.material_renderer import MaterialSubRenderer
from handlers.renderers.complex.schedule import (
    ScheduleHeaderBuilder,
    ScheduleRowBuilder,
    style_schedule_cell,
)


class ScheduleSubRenderer(BaseSubRenderer):

    _style_schedule_cell = staticmethod(style_schedule_cell)
    _create_schedule_table = staticmethod(ScheduleHeaderBuilder.create_schedule_table)
    _replace_table_in_place = staticmethod(ScheduleHeaderBuilder.replace_table_in_place)
    _sync_activity_headers = staticmethod(ScheduleHeaderBuilder.sync_activity_headers)
    _setup_initial_total_row = staticmethod(ScheduleHeaderBuilder.setup_initial_total_row)
    _setup_header_rows = staticmethod(ScheduleHeaderBuilder.setup_header_rows)
    _merge_header_cells = staticmethod(ScheduleHeaderBuilder.merge_header_cells)
    _set_header_texts = staticmethod(ScheduleHeaderBuilder.set_header_texts)
    _style_header_cells = staticmethod(ScheduleHeaderBuilder.style_header_cells)
    _build_col_twips = staticmethod(ScheduleHeaderBuilder.build_col_twips)
    _apply_column_widths = staticmethod(ScheduleHeaderBuilder.apply_column_widths)
    _detect_header_count = staticmethod(ScheduleRowBuilder.detect_header_count)
    _format_number = staticmethod(ScheduleRowBuilder.format_number)
    _format_clos_text = staticmethod(ScheduleRowBuilder.format_clos_text)
    _format_assessments_text = staticmethod(ScheduleRowBuilder.format_assessments_text)
    _format_materials_text = staticmethod(ScheduleRowBuilder.format_materials_text)
    _extract_activity_data = staticmethod(extract_session_activity)
    _fill_session_row = staticmethod(ScheduleRowBuilder.fill_session_row)
    _resolve_session_col_alignment = staticmethod(ScheduleRowBuilder.resolve_session_col_alignment)
    _align_session_cells = staticmethod(ScheduleRowBuilder.align_session_cells)
    _populate_schedule_table = staticmethod(ScheduleRowBuilder.populate_schedule_table)
    _detach_total_row = staticmethod(ScheduleRowBuilder.detach_total_row)
    _update_total_row = staticmethod(ScheduleRowBuilder.update_total_row)

    def can_render(self, sub_section: dict) -> bool:
        if not isinstance(sub_section, dict):
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code == TEACHING_SESSIONS_CODE

    @staticmethod
    def _resolve_activity_specs(sub_section: dict, context: dict | None = None) -> list[dict]:
        block_cfg = sub_section.get("_block_config")
        if not block_cfg and isinstance(context, dict):
            block_cfg = context.get("_schedule_block_config")
        template = context.get("_template") if isinstance(context, dict) else None
        raw_activities = resolve_template_schedule_activities(
            template=template,
            block_config=block_cfg,
        )
        return build_schedule_activity_specs(raw_activities)

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, list):
            return

        activity_specs = self._resolve_activity_specs(sub_section, context)
        material_index_map = self._resolve_material_index_map(context)
        clo_index_map = self._resolve_clo_index_map(context)
        expected_cols = 5 + 2 * len(activity_specs)
        flat_items = self._flatten_items(ref_data)
        grouped = self._group_by_schedule(flat_items)
        tables_map = self._map_schedule_tables(doc)

        for group_id, group_name, items in grouped:
            if not items:
                continue
            existing_tbl = self._find_matching_table(tables_map, group_name)
            target_table = self._ensure_compatible_table(
                doc, existing_tbl, group_name, activity_specs, expected_cols
            )
            self._keep_group_heading_with_table(target_table)
            self.set_table_group_id(target_table, group_id)
            ScheduleRowBuilder.populate_schedule_table(
                target_table,
                items,
                activity_specs,
                material_index_map=material_index_map,
                clo_index_map=clo_index_map,
            )
            ScheduleHeaderBuilder.apply_column_widths(target_table, activity_specs)

    @staticmethod
    def _resolve_clo_index_map(context: dict | None) -> dict[str, int]:
        if not isinstance(context, dict):
            return {}
        cached = context.get("_clo_index_map")
        if isinstance(cached, dict) and cached:
            return cached
        raw_clos = context.get("course_learning_outcomes")
        if isinstance(raw_clos, list):
            from handlers.renderers.complex.clo_renderer import CLOSubRenderer
            return CLOSubRenderer.build_clo_index_map(raw_clos)
        return {}

    @staticmethod
    def _resolve_material_index_map(context: dict | None) -> dict[str, int]:
        if not isinstance(context, dict):
            return {}
        cached = context.get("_material_index_map")
        if isinstance(cached, dict) and cached:
            return cached
        raw_mats = context.get("learning_material") or context.get("learning_materials")
        if isinstance(raw_mats, list):
            return MaterialSubRenderer.build_material_index_map(raw_mats)
        return {}

    @classmethod
    def _ensure_compatible_table(
        cls,
        doc: Document,
        target_table,
        group_title: str,
        activity_specs: list[dict],
        expected_cols: int,
    ):
        if not target_table:
            return ScheduleHeaderBuilder.create_schedule_table(doc, group_title, activity_specs)
        if len(target_table.columns) >= 7 and len(target_table.columns) != expected_cols:
            return ScheduleHeaderBuilder.replace_table_in_place(doc, target_table, activity_specs)
        if len(target_table.columns) == expected_cols:
            ScheduleHeaderBuilder.sync_activity_headers(target_table, activity_specs)
        return target_table

    @staticmethod
    def _flatten_items(items: list) -> list:
        from .schedule.schedule_helpers import flatten_schedule_items

        return flatten_schedule_items(items)

    @staticmethod
    def set_table_group_id(table, group_id: int) -> None:
        parent = getattr(table, "_parent", None)
        tbl_el = getattr(table, "_tbl", None)
        if parent is None or tbl_el is None:
            return
        group_map = getattr(parent, "_schedule_table_group_ids", None)
        if group_map is None:
            group_map = {}
            parent._schedule_table_group_ids = group_map
        group_map[tbl_el] = group_id

    @staticmethod
    def get_table_group_id(table) -> int:
        parent = getattr(table, "_parent", None)
        tbl_el = getattr(table, "_tbl", None)
        if parent is None or tbl_el is None:
            return 0
        group_map = getattr(parent, "_schedule_table_group_ids", None)
        if not isinstance(group_map, dict):
            return 0
        return int(group_map.get(tbl_el, 0))

    @staticmethod
    def _group_by_schedule(items: list) -> list[tuple[int, str, list]]:
        groups_by_key: dict = {}
        meta_by_key: dict = {}
        for item in items:
            g_obj = item.get("schedule_group") or {}
            g_id = int(g_obj.get("id") or 0) if isinstance(g_obj, dict) else 0
            g_name = (g_obj.get("name") or "").strip() if isinstance(g_obj, dict) else ""
            dedup_key = g_id if g_id > 0 else (g_name.lower() or "default")
            if dedup_key not in groups_by_key:
                groups_by_key[dedup_key] = []
                meta_by_key[dedup_key] = (g_id, g_name or "Kế hoạch giảng dạy")
            groups_by_key[dedup_key].append(item)
        return [
            (meta_by_key[k][0], meta_by_key[k][1], g_items)
            for k, g_items in groups_by_key.items()
        ]

    @staticmethod
    def _find_matching_table(tables_map: dict, group_name: str):
        norm = (group_name or "").strip().lower()
        if not norm:
            return None
        if norm in tables_map:
            return tables_map[norm]
        for heading_text, tbl in tables_map.items():
            if norm in heading_text or heading_text in norm:
                return tbl
        return None

    @staticmethod
    def _keep_group_heading_with_table(table) -> None:
        prev = table._element.getprevious()
        if prev is None or not prev.tag.endswith("p"):
            return
        from handlers.docx_utils import get_or_add_xml
        p_pr = get_or_add_xml(prev, "pPr", insert_first=True)
        get_or_add_xml(p_pr, "keepNext")

    @staticmethod
    def _map_schedule_tables(doc: Document) -> dict:
        mapping = {}
        for table in doc.tables:
            prev = table._element.getprevious()
            if prev is None or not prev.tag.endswith("p"):
                continue
            p_text = docx.text.paragraph.Paragraph(prev, doc).text.strip().lower()
            if p_text:
                mapping[p_text] = table
        return mapping
