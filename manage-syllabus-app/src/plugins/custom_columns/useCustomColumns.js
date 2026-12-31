import { useMemo } from "react";
import { useSyllabusStore } from "../../store/useSyllabusStore";

const EMPTY_ARRAY = [];
const EMPTY_OBJECT = {};

export const buildCustomValueKey = (colId, rowScope) =>
  rowScope !== undefined && rowScope !== null && rowScope !== ""
    ? `${colId}_${rowScope}`
    : colId;

export const resolveCustomFieldValue = (
  customValues = EMPTY_OBJECT,
  col = EMPTY_OBJECT,
  rowScope,
  fallbackToColKey = true,
) => {
  const scopedKey = buildCustomValueKey(col.id, rowScope);
  if (customValues[scopedKey] !== undefined) {
    return customValues[scopedKey];
  }
  if (fallbackToColKey && scopedKey !== col.id && customValues[col.id] !== undefined) {
    return customValues[col.id];
  }
  return col.default_value ?? "";
};

export const useCustomColumns = (tableCodes, filterFn = null) => {
  const customColumns = useSyllabusStore((state) => state.customColumns) || EMPTY_ARRAY;
  const customValues = useSyllabusStore((state) => state.customValues) || EMPTY_OBJECT;
  const updateCustomValue = useSyllabusStore((state) => state.updateCustomValue);

  const normalizedCodes = useMemo(
    () => (Array.isArray(tableCodes) ? tableCodes : [tableCodes]),
    [tableCodes],
  );

  const columns = useMemo(
    () =>
      customColumns.filter((col) => {
        if (!col || col.is_active === false) return false;
        if (!normalizedCodes.includes(col.table_code)) return false;
        return filterFn ? filterFn(col) : true;
      }),
    [customColumns, normalizedCodes, filterFn],
  );

  return { columns, customValues, updateCustomValue };
};

export default useCustomColumns;
