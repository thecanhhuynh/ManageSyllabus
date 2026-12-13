"""Facade ScheduleSubRenderer điều phối ScheduleHeaderBuilder và ScheduleRowBuilder."""
import docx.text.paragraph
from docx import Document

from handlers.activity_utils import (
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
    """Điền kế hoạch giảng dạy vào bảng tương ứng theo nhóm lịch học."""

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
        """Kiểm tra tiểu mục có phải kế hoạch giảng dạy không."""
        if not isinstance(sub_section, dict):
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code in {"teaching_schedule", "teaching_sessions"}

    @staticmethod
    def _resolve_activity_specs(sub_section: dict, context: dict | None = None) -> list[dict]:
        """Xác định cấu hình cột hoạt động từ mẫu và ngữ cảnh."""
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
        """Render kế hoạch giảng dạy theo từng nhóm ca học."""
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, list):
            return

        activity_specs = self._resolve_activity_specs(sub_section, context)
        material_index_map = self._resolve_material_index_map(context)
        expected_cols = 5 + 2 * len(activity_specs)
        flat_items = self._flatten_items(ref_data)
        grouped = self._group_by_schedule(flat_items)
        tables_map = self._map_schedule_tables(doc)

        for group_key, items in grouped.items():
            if not items:
                continue
            target_table = self._ensure_compatible_table(
                doc, tables_map.get(group_key), group_key, activity_specs, expected_cols
            )
            ScheduleRowBuilder.populate_schedule_table(
                target_table, items, activity_specs, material_index_map=material_index_map
            )
            ScheduleHeaderBuilder.apply_column_widths(target_table, activity_specs)

    @staticmethod
    def _resolve_material_index_map(context: dict | None) -> dict[str, int]:
        """Lấy bảng ánh xạ số thứ tự học liệu từ ngữ cảnh render."""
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
        group_key: str,
        activity_specs: list[dict],
        expected_cols: int,
    ):
        """Đảm bảo bảng lịch học có cấu trúc cột khớp cấu hình."""
        if not target_table:
            return ScheduleHeaderBuilder.create_schedule_table(doc, group_key, activity_specs)
        if len(target_table.columns) >= 7 and len(target_table.columns) != expected_cols:
            return ScheduleHeaderBuilder.replace_table_in_place(doc, target_table, activity_specs)
        if len(target_table.columns) == expected_cols:
            ScheduleHeaderBuilder.sync_activity_headers(target_table, activity_specs)
        return target_table

    @staticmethod
    def _flatten_items(items: list) -> list:
        """Trải phẳng dữ liệu buổi học lồng nhau kèm nhóm lịch."""
        flat = []
        for item in items:
            if not isinstance(item, dict):
                continue
            sessions = item.get("teaching_sessions")
            if not isinstance(sessions, list):
                flat.append(item)
                continue
            group_obj = item.get("schedule_group")
            for session in sessions:
                if not isinstance(session, dict):
                    continue
                copy_s = dict(session)
                if group_obj and "schedule_group" not in copy_s:
                    copy_s["schedule_group"] = group_obj
                flat.append(copy_s)
        return flat

    @staticmethod
    def _group_by_schedule(items: list) -> dict:
        """Phân nhóm các buổi học theo ca sáng, tối và thực hành."""
        grouped = {"morning": [], "evening": [], "practice": []}
        for item in items:
            g_obj = item.get("schedule_group") or {}
            g_name = g_obj.get("name", "").lower() if isinstance(g_obj, dict) else ""
            if "thực hành" in g_name or "practice" in g_name:
                grouped["practice"].append(item)
            elif "chiều" in g_name or "tối" in g_name or "evening" in g_name:
                grouped["evening"].append(item)
            else:
                grouped["morning"].append(item)
        return grouped

    @staticmethod
    def _map_schedule_tables(doc: Document) -> dict:
        """Ánh xạ các bảng lịch học có sẵn theo tiêu đề phía trên."""
        mapping = {}
        for table in doc.tables:
            prev = table._element.getprevious()
            if prev is None or not prev.tag.endswith("p"):
                continue
            p_text = docx.text.paragraph.Paragraph(prev, doc).text.strip().lower()
            if "thực hành" in p_text:
                mapping["practice"] = table
            elif "buổi tối" in p_text or "buổi chiều" in p_text:
                mapping["evening"] = table
            elif "buổi sáng" in p_text:
                mapping["morning"] = table
        return mapping
