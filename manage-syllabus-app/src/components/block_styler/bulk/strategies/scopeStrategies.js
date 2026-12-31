import React from "react";
import { Select } from "antd";

export const BLOCK_TYPE_OPTIONS = [
  { value: "text", label: "Đoạn văn bản" },
  { value: "selection", label: "Mục lựa chọn (ô đánh dấu)" },
  { value: "reference", label: "Bảng dữ liệu hệ thống" },
  { value: "table", label: "Bảng tự thiết kế" },
];

export const BULK_SCOPE_STRATEGIES = {
  all: {
    value: "all",
    label: "Tất cả mục con",
    defaultValue: null,
    filterBlocks: (activeBlocks) => activeBlocks,
    validate: () => null,
    renderPicker: () => null,
  },
  main_section: {
    value: "main_section",
    label: "Theo phần lớn (I, II...)",
    defaultValue: null,
    filterBlocks: (activeBlocks, mainSections, scopeValue) => {
      if (!scopeValue) return [];
      const ms = (mainSections || []).find((m) => String(m.id) === String(scopeValue));
      if (!ms) return [];
      const subCodes = new Set((ms.sub_sections || []).map((s) => s.code));
      return activeBlocks.filter(
        (b) =>
          subCodes.has(b.code) ||
          subCodes.has(b.config?.code) ||
          subCodes.has(b.config?.table_code),
      );
    },
    validate: (scopeValue) =>
      scopeValue ? null : "Vui lòng chọn giá trị cho phạm vi.",
    renderPicker: ({ scopeValue, onValueChange, mainSectionOptions }) => (
      <Select
        className="w-full mt-2.5"
        value={scopeValue}
        onChange={onValueChange}
        options={mainSectionOptions}
        placeholder="Chọn phần lớn..."
      />
    ),
  },
  block_type: {
    value: "block_type",
    label: "Theo loại khối nội dung",
    defaultValue: null,
    filterBlocks: (activeBlocks, _, scopeValue) =>
      scopeValue ? activeBlocks.filter((b) => b.block_type === scopeValue) : [],
    validate: (scopeValue) =>
      scopeValue ? null : "Vui lòng chọn giá trị cho phạm vi.",
    renderPicker: ({ scopeValue, onValueChange }) => (
      <Select
        className="w-full mt-2.5"
        value={scopeValue}
        onChange={onValueChange}
        options={BLOCK_TYPE_OPTIONS}
        placeholder="Chọn loại khối nội dung..."
      />
    ),
  },
  selected: {
    value: "selected",
    label: "Chọn từng mục con",
    defaultValue: [],
    filterBlocks: (activeBlocks, _, scopeValue) => {
      if (!Array.isArray(scopeValue) || scopeValue.length === 0) return [];
      const idSet = new Set(scopeValue.map(String));
      return activeBlocks.filter(
        (b) => idSet.has(String(b.id)) || idSet.has(String(b.code)),
      );
    },
    validate: (scopeValue) =>
      Array.isArray(scopeValue) && scopeValue.length > 0
        ? null
        : "Vui lòng chọn ít nhất một mục con.",
    renderPicker: ({ scopeValue, onValueChange, blockOptions }) => (
      <Select
        mode="multiple"
        allowClear
        showSearch
        optionFilterProp="label"
        className="w-full mt-2.5"
        value={Array.isArray(scopeValue) ? scopeValue : []}
        onChange={onValueChange}
        options={blockOptions}
        placeholder="Chọn một hoặc nhiều mục con..."
      />
    ),
  },
};

export const BULK_SCOPE_LIST = Object.values(BULK_SCOPE_STRATEGIES);

export const resolveScopeStrategy = (scope) =>
  BULK_SCOPE_STRATEGIES[scope] || BULK_SCOPE_STRATEGIES.all;

export const filterBlocksByScope = (
  blocks = [],
  mainSections = [],
  scope = "all",
  scopeValue = null,
) => {
  const activeBlocks = (blocks || []).filter((b) => b && b.is_active !== false);
  return resolveScopeStrategy(scope).filterBlocks(activeBlocks, mainSections, scopeValue);
};
