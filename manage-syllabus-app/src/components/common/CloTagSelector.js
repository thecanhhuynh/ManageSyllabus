import React, { useState, useMemo } from "react";
import { Select } from "antd";
import { PlusOutlined, CloseOutlined } from "@ant-design/icons";

const resolveCloLabel = (id, optionMap) => {
  const opt = optionMap.get(String(id));
  return opt?.tagLabel || opt?.label || `CLO${id}`;
};

/**
 * Bộ chọn CLO dạng thẻ pill xanh kèm nút xóa đỏ và nút thêm viền nét đứt (+ CLO),
 * dùng chung cho Kế hoạch giảng dạy và Đánh giá môn học.
 */
const CloTagSelector = ({
  selectedIds = [],
  options = [],
  onChange,
  disabled = false,
  placeholder = "+ CLO",
}) => {
  const [isAdding, setIsAdding] = useState(false);

  const optionMap = useMemo(() => {
    const map = new Map();
    (options || []).forEach((opt) => map.set(String(opt.value), opt));
    return map;
  }, [options]);

  const availableOptions = useMemo(() => {
    const selectedSet = new Set((selectedIds || []).map(String));
    return (options || []).filter((opt) => !selectedSet.has(String(opt.value)));
  }, [options, selectedIds]);

  const handleRemove = (targetId) => {
    if (disabled || !onChange) return;
    onChange((selectedIds || []).filter((id) => String(id) !== String(targetId)));
  };

  const handleAdd = (newId) => {
    if (disabled || !onChange || newId === undefined || newId === null) return;
    const exists = (selectedIds || []).some((id) => String(id) === String(newId));
    if (!exists) {
      onChange([...(selectedIds || []), newId]);
    }
    setIsAdding(false);
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5 min-h-[32px] px-2 py-1 bg-white border border-gray-200 rounded-md hover:border-blue-300 transition-colors">
      {(selectedIds || []).map((id) => (
        <span
          key={String(id)}
          className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-[4px] text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200"
        >
          <span>{resolveCloLabel(id, optionMap)}</span>
          {!disabled && (
            <button
              type="button"
              aria-label={`Xóa ${resolveCloLabel(id, optionMap)}`}
              onClick={() => handleRemove(id)}
              className="inline-flex items-center justify-center text-gray-400 hover:text-red-500 cursor-pointer border-0 bg-transparent p-0 leading-none transition-colors"
            >
              <CloseOutlined className="text-[10px]" />
            </button>
          )}
        </span>
      ))}

      {!disabled && isAdding && (
        <Select
          size="small"
          autoFocus
          defaultOpen
          showSearch
          optionFilterProp="label"
          placeholder="Chọn CLO..."
          options={availableOptions}
          onChange={handleAdd}
          onBlur={() => setIsAdding(false)}
          className="min-w-[115px] text-[11px]"
          popupMatchSelectWidth={false}
        />
      )}

      {!disabled && !isAdding && (
        <button
          type="button"
          onClick={() => setIsAdding(true)}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-[4px] text-xs font-medium text-gray-500 hover:text-blue-600 hover:border-blue-400 bg-white border border-dashed border-gray-300 cursor-pointer transition-colors"
        >
          <PlusOutlined className="text-[9px]" />
          <span>{placeholder.replace(/^\+\s*/, "")}</span>
        </button>
      )}

      {disabled && (!selectedIds || selectedIds.length === 0) && (
        <span className="text-xs text-gray-400 italic">Chưa chọn CLO</span>
      )}
    </div>
  );
};

export default CloTagSelector;
