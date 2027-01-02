import React from "react";
import { Divider, Button, Tag, Tooltip, Popconfirm } from "antd";
import { PlusOutlined, EditOutlined, DeleteOutlined } from "@ant-design/icons";
import { WarningAlert } from "../../common";
import {
  TABLE_DEFAULT_COLUMNS,
  SCHEDULE_PRESETS,
  COLUMN_TYPE_LABELS,
} from "../config/blockStyleConstants";

const CustomColumnItem = ({
  col,
  index,
  tableCode,
  baseColCount,
  isNested,
  isTextMode = false,
  onEdit,
  onDelete,
}) => {
  const uniqueKey = col.column_key || col.id || index;
  const resolvedBaseCount =
    typeof baseColCount === "number" && baseColCount > 0
      ? baseColCount
      : (TABLE_DEFAULT_COLUMNS[tableCode] || []).length;
  const colNumber = resolvedBaseCount + index + 1;
  const colTitle =
    tableCode === "teaching_sessions"
      ? `Cột (${colNumber}): ${col.column_label}`
      : col.column_label;

  const levelTag = isNested && col.level && (
    <Tag color={col.level === "root" ? "blue" : "orange"} className="mr-0 text-[10px]">
      {col.level === "root"
        ? tableCode === "course_learning_outcomes"
          ? "CO"
          : "Loại"
        : tableCode === "course_learning_outcomes"
          ? "CLO"
          : "Bài"}
    </Tag>
  );

  return (
    <div
      key={uniqueKey}
      className="p-2.5 bg-blue-50/60 border border-blue-200 rounded-md flex items-center justify-between hover:bg-blue-50 transition-colors"
    >
      <div className="flex-1 min-w-0 mr-2 flex items-center gap-2 flex-wrap">
        <span className="text-xs font-semibold text-blue-950 truncate">
          {colTitle}
        </span>
        <Tag color={col.is_draft ? "orange" : "blue"} className="mr-0 text-[10px]">
          {col.is_draft ? "Chưa lưu" : (COLUMN_TYPE_LABELS[col.column_type] || "Văn bản")}
        </Tag>
        {levelTag}
        {col.default_value && (
          <span className="text-[11px] text-gray-500 font-normal">
            Mặc định:{" "}
            <code className="text-gray-700 bg-white px-1 py-0.5 rounded border border-gray-200">
              "{col.default_value}"
            </code>
          </span>
        )}
      </div>
      <div className="flex items-center gap-1 shrink-0">
        <Tooltip title="Chỉnh sửa">
          <Button
            size="small"
            type="text"
            icon={<EditOutlined />}
            onClick={() => onEdit(col)}
          />
        </Tooltip>
        <Popconfirm
          title={
            col.is_draft
              ? (isTextMode ? "Xóa dòng chưa lưu?" : "Xóa cột chưa lưu?")
              : (isTextMode ? "Xóa dòng đã lưu?" : "Xóa cột đã lưu?")
          }
          description={
            col.is_draft
              ? (isTextMode ? "Dòng chưa lưu này sẽ bị gỡ khỏi danh sách." : "Cột chưa lưu này sẽ bị gỡ khỏi danh sách.")
              : (isTextMode
                  ? "Dòng thông tin này sẽ được ẩn khỏi tất cả đề cương dùng biểu mẫu này."
                  : "Cột này sẽ được ẩn khỏi tất cả các bảng dùng biểu mẫu này.")
          }
          onConfirm={() => onDelete(col)}
          okText="Xóa"
          cancelText="Hủy"
        >
          <Button type="text" danger icon={<DeleteOutlined />} size="small" />
        </Popconfirm>
      </div>
    </div>
  );
};

export const CustomColumnSection = ({
  tableCode,
  baseColCount,
  supportsCustomColumn,
  isNested,
  isTextMode = false,
  draftCustomColumns = [],
  onOpenAdd,
  onApplyPreset,
  onEditColumn,
  onDeleteColumn,
}) => {
  if (!supportsCustomColumn) return null;
  const isScheduleTable = tableCode === "teaching_sessions";
  const sectionTitle = isTextMode ? "Dòng thông tin bổ sung" : "Cột trong bảng";
  const addButtonLabel = isTextMode ? "Thêm dòng mới" : "Thêm cột tùy biến";
  const emptyText = isTextMode
    ? "Chưa có dòng thông tin bổ sung nào."
    : "Chưa có cột tùy biến nào.";

  return (
    <div>
      <Divider className="my-3" />
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-xs font-bold uppercase text-gray-500 m-0">
          {sectionTitle}
        </h4>
        <Button
          type="dashed"
          size="small"
          icon={<PlusOutlined />}
          onClick={onOpenAdd}
        >
          {addButtonLabel}
        </Button>
      </div>

      {isScheduleTable && (
        <WarningAlert
          className="mb-3"
          message="Trang khổ ngang (A4)"
          description="Cột tùy biến sẽ tự động được áp dụng đồng bộ cho tất cả các nhóm lịch học."
        />
      )}

      {isScheduleTable && draftCustomColumns.length < 10 && (
        <div className="mb-3">
          <span className="text-[11px] text-gray-500 font-medium block mb-1.5">
            Gợi ý thêm nhanh:
          </span>
          <div className="flex flex-wrap gap-1.5">
            {SCHEDULE_PRESETS.map((preset) => (
              <Button
                key={preset.label}
                size="small"
                type="dashed"
                className="text-xs text-blue-700 border-blue-300 hover:border-blue-500 hover:text-blue-800 bg-white"
                icon={<PlusOutlined className="text-[10px]" />}
                onClick={() => onApplyPreset(preset)}
              >
                {preset.label}
              </Button>
            ))}
          </div>
        </div>
      )}

      {draftCustomColumns.length === 0 && (
        <p className="text-xs text-gray-400 italic">{emptyText}</p>
      )}

      {draftCustomColumns.length > 0 && (
        <div className="space-y-2">
          {draftCustomColumns.map((col, index) => (
            <CustomColumnItem
              key={col.column_key || col.id || index}
              col={col}
              index={index}
              tableCode={tableCode}
              baseColCount={baseColCount}
              isNested={isNested}
              isTextMode={isTextMode}
              onEdit={onEditColumn}
              onDelete={onDeleteColumn}
            />
          ))}
        </div>
      )}
    </div>
  );
};

export default CustomColumnSection;
