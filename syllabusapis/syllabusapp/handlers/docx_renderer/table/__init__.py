"""Package con quản lý cấu trúc, custom columns, độ rộng và nhãn bảng DOCX."""
from .custom_column_strategies import (
    CREDIT_NUMERIC_COLUMN_TYPES,
    NESTED_TABLES,
    CreditColumnStrategy,
    CustomColumnStrategy,
    HorizontalColumnStrategy,
    KeyValueColumnStrategy,
    NestedColumnStrategy,
    ScheduleColumnStrategy,
    append_horizontal_custom_columns,
    is_key_value_table,
    resolve_custom_value,
    split_credit_custom_columns,
)
from .label_overrider import TableLabelOverrider
from .width_calculator import (
    COMPACT_COL_THRESHOLD,
    PRINTABLE_LANDSCAPE_TABLE_WIDTH,
    PRINTABLE_TABLE_WIDTH,
    SCHEDULE_TABLE_CODES,
    ULTRA_COMPACT_COL_THRESHOLD,
    TableWidthCalculator,
)

__all__ = [
    "CREDIT_NUMERIC_COLUMN_TYPES",
    "NESTED_TABLES",
    "CustomColumnStrategy",
    "KeyValueColumnStrategy",
    "ScheduleColumnStrategy",
    "CreditColumnStrategy",
    "NestedColumnStrategy",
    "HorizontalColumnStrategy",
    "append_horizontal_custom_columns",
    "is_key_value_table",
    "resolve_custom_value",
    "split_credit_custom_columns",
    "TableLabelOverrider",
    "TableWidthCalculator",
    "PRINTABLE_TABLE_WIDTH",
    "PRINTABLE_LANDSCAPE_TABLE_WIDTH",
    "COMPACT_COL_THRESHOLD",
    "ULTRA_COMPACT_COL_THRESHOLD",
    "SCHEDULE_TABLE_CODES",
]
