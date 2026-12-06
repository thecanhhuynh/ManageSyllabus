"""Facade TableManager điều phối CustomColumnStrategy, TableWidthCalculator và TableLabelOverrider."""
from syllabuses.models import Syllabus

from .table import (
    COMPACT_COL_THRESHOLD,
    CREDIT_NUMERIC_COLUMN_TYPES,
    NESTED_TABLES,
    PRINTABLE_LANDSCAPE_TABLE_WIDTH,
    PRINTABLE_TABLE_WIDTH,
    SCHEDULE_TABLE_CODES as APPEND_ALL_TABLES,
    ULTRA_COMPACT_COL_THRESHOLD,
    CreditColumnStrategy,
    HorizontalColumnStrategy,
    KeyValueColumnStrategy,
    NestedColumnStrategy,
    ScheduleColumnStrategy,
    TableLabelOverrider,
    TableWidthCalculator,
    append_horizontal_custom_columns,
    is_key_value_table,
    resolve_custom_value,
    split_credit_custom_columns,
)


class TableManager:
    """Facade quản lý cấu trúc, custom columns, độ rộng cột và ghi đè nhãn cho bảng DOCX."""

    PRINTABLE_TABLE_WIDTH = PRINTABLE_TABLE_WIDTH
    PRINTABLE_LANDSCAPE_TABLE_WIDTH = PRINTABLE_LANDSCAPE_TABLE_WIDTH
    COLUMN_KEY_PATTERNS = TableLabelOverrider.COLUMN_KEY_PATTERNS
    TABLE_COLUMN_KEY_MAP = TableLabelOverrider.TABLE_COLUMN_KEY_MAP
    KV_KEY_PATTERNS = TableLabelOverrider.KV_KEY_PATTERNS

    _STRATEGIES = (
        KeyValueColumnStrategy(),
        ScheduleColumnStrategy(),
        CreditColumnStrategy(),
        NestedColumnStrategy(),
        HorizontalColumnStrategy(),
    )

    _split_credit_custom_columns = staticmethod(split_credit_custom_columns)
    _resolve_custom_value = staticmethod(resolve_custom_value)
    _is_key_value_table = staticmethod(is_key_value_table)
    _append_horizontal_custom_columns = staticmethod(append_horizontal_custom_columns)
    _build_dynamic_schedule_maps = staticmethod(TableWidthCalculator.build_dynamic_schedule_maps)
    _apply_column_width = staticmethod(TableWidthCalculator.apply_column_width)
    _resolve_weights = staticmethod(TableWidthCalculator.resolve_weights)
    _apply_widths_to_cells = staticmethod(TableWidthCalculator.apply_widths_to_cells)
    _apply_compact_table_layout = staticmethod(TableWidthCalculator.apply_compact_table_layout)
    _merge_nested_custom_columns = staticmethod(NestedColumnStrategy.merge_nested_columns)
    _detect_groups_in_column0 = staticmethod(NestedColumnStrategy.detect_groups_in_column0)
    _detect_schedule_header_count = staticmethod(ScheduleColumnStrategy.detect_header_count)
    _has_schedule_total_row = staticmethod(ScheduleColumnStrategy.has_total_row)
    _update_cell_text = staticmethod(TableLabelOverrider.update_cell_text)

    @classmethod
    def _append_schedule_custom_columns(cls, table, custom_columns, syllabus=None, object_ids=None) -> None:
        """Ủy quyền chèn cột tùy biến bảng kế hoạch giảng dạy cho ScheduleColumnStrategy."""
        ScheduleColumnStrategy().append(table, custom_columns, syllabus=syllabus, object_ids=object_ids, table_code="teaching_sessions")

    @classmethod
    def _apply_custom_columns(
        cls,
        tables: list,
        custom_columns: list[dict],
        block,
        syllabus: Syllabus | None,
        object_ids: list[str] | None,
        target_table_index: int,
        table_code: str,
    ) -> None:
        """Điều phối chèn các cột tùy biến vào một hoặc toàn bộ bảng."""
        block_cfg = getattr(block, "config", None)
        if table_code in APPEND_ALL_TABLES:
            for tbl in tables:
                cls._append_custom_columns_to_tables(
                    [tbl], custom_columns, template_id=block.template_id,
                    syllabus=syllabus, object_ids=object_ids, target_table_index=0,
                    table_code=table_code, block_config=block_cfg,
                )
            return

        cls._append_custom_columns_to_tables(
            tables, custom_columns, template_id=block.template_id,
            syllabus=syllabus, object_ids=object_ids,
            target_table_index=target_table_index, table_code=table_code,
            block_config=block_cfg,
        )

    @classmethod
    def _append_custom_columns_to_tables(
        cls,
        tables: list,
        custom_columns: list[dict] | None,
        template_id: int | None = None,
        syllabus: Syllabus | None = None,
        object_ids: list[str] | None = None,
        target_table_index: int = 0,
        table_code: str | None = None,
        block_config: dict | None = None,
    ) -> None:
        """Chọn đúng CustomColumnStrategy và chèn cột tùy biến vào bảng mục tiêu."""
        if not tables or not custom_columns or target_table_index >= len(tables):
            return
        table = tables[target_table_index]
        if not getattr(table, "rows", None) or len(table.rows) == 0:
            return

        for strategy in cls._STRATEGIES:
            if strategy.can_apply(table, table_code):
                strategy.append(
                    table,
                    custom_columns,
                    syllabus=syllabus,
                    object_ids=object_ids,
                    table_code=table_code,
                    block_config=block_config,
                )
                return

    @staticmethod
    def _resolve_column_keys(table, code: str, custom_columns: list[dict] | None = None) -> list[str]:
        """Resolve danh sách column_key cho table."""
        if not table or not table.rows:
            return []
        credit_cols = ["credit_total", "number_theory", "number_practice", "hour_self_study"]
        active_custom = custom_columns
        if code == "credit":
            active_custom, _ = split_credit_custom_columns(custom_columns)
        keys = []
        for idx in range(len(table.rows[0].cells)):
            if code == "credit" and idx < len(credit_cols):
                keys.append(credit_cols[idx])
            else:
                custom_idx = idx - len(credit_cols) if code == "credit" else idx
                if active_custom and 0 <= custom_idx < len(active_custom):
                    keys.append(active_custom[custom_idx].get("column_key") or str(idx))
                else:
                    keys.append(str(idx))
        return keys

    @classmethod
    def _apply_label_overrides_to_table(
        cls,
        table,
        table_code: str,
        label_overrides: dict,
        block_config: dict | None = None,
    ) -> None:
        """Ủy quyền ghi đè nhãn tiêu đề bảng cho TableLabelOverrider."""
        TableLabelOverrider.apply(
            table,
            table_code=table_code,
            label_overrides=label_overrides,
            is_key_value=is_key_value_table(table),
            block_config=block_config,
        )
