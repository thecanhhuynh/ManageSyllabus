import React from "react";
import { Button, Tooltip } from "antd";
import { EyeOutlined, QuestionCircleOutlined, ReloadOutlined } from "@ant-design/icons";
import { BlockInlinePreview } from "../../block_preview";

/**
 * Khung xem trước trực tiếp (Live Preview) trong BlockFormatDrawer, kèm nút đặt lại độ rộng cột mặc định.
 */
export const BlockLivePreviewPane = ({
  block,
  resolvedTemplateId,
  titleStyle,
  contentStyle,
  draftCustomColumns,
  columnWidthFormula,
  onColumnWidthChange = null,
  onResetColumnWidth = null,
  isTableBlock,
  displayType,
  textFormat,
  listBullet = "bullet",
  cellAlignments,
  setCellAlignments,
  columnsMetadata,
  handleUpdateColumnLabel,
  handleResetColumnLabel,
  tableLabelOverrides,
  draftActivityTypes,
  isScheduleBlock,
  mobileViewTab,
  inline = false,
}) => (
  <div
    className={`${
      inline
        ? "flex flex-col min-w-0 w-full"
        : `lg:col-span-7 border-t lg:border-t-0 lg:border-l border-gray-200 pt-4 lg:pt-0 lg:pl-6 flex flex-col min-w-0 ${
            mobileViewTab === "editor" ? "hidden lg:flex" : "flex"
          }`
    }`}
  >
    <div className="text-xs font-bold uppercase text-gray-500 mb-3 flex items-center justify-between gap-2">
      <span className="flex items-center gap-1.5 text-[#1890ff] font-semibold">
        <EyeOutlined /> Bản xem trước (Live Preview)
      </span>
      <div className="flex items-center gap-2">
        {isTableBlock && displayType === "TABLE" && onResetColumnWidth && (
          <Tooltip title="Đặt lại độ rộng cột mặc định">
            <Button
              size="small"
              icon={<ReloadOutlined />}
              onClick={onResetColumnWidth}
              className="text-[12px] h-7 px-2.5 flex items-center rounded-[6px]"
            >
              Đặt lại độ rộng
            </Button>
          </Tooltip>
        )}
        {isTableBlock && displayType === "TABLE" && (
          <Tooltip
            title="Click ô để sửa tên/căn lề • Kéo viền cột để đổi độ rộng"
            placement="left"
          >
            <button
              type="button"
              aria-label="Hướng dẫn tương tác bảng xem trước"
              className="inline-flex items-center justify-center w-6 h-6 rounded-full border border-[#cbd5e1] bg-white text-[#64748b] hover:text-[#1890ff] hover:border-[#1890ff] cursor-pointer transition-colors"
            >
              <QuestionCircleOutlined className="text-[13px]" />
            </button>
          </Tooltip>
        )}
      </div>
    </div>
    <div className="flex-1 overflow-y-auto overflow-x-auto bg-gray-50/70 p-3 rounded-lg border border-gray-200 min-h-[300px]">
      <BlockInlinePreview
        blockId={block.id}
        templateId={resolvedTemplateId}
        titleStyle={titleStyle}
        contentStyle={contentStyle}
        customColumns={draftCustomColumns}
        columnWidthFormula={columnWidthFormula}
        onColumnWidthChange={onColumnWidthChange}
        interactiveCellAlign={isTableBlock && displayType === "TABLE"}
        cellAlignments={cellAlignments}
        onCellAlignmentChange={setCellAlignments}
        columnsMetadata={columnsMetadata}
        onUpdateColumnLabel={handleUpdateColumnLabel}
        onResetColumnLabel={handleResetColumnLabel}
        blockConfig={{
          ...(block.config || {}),
          display_type: displayType,
          text_format: textFormat,
          list_bullet: listBullet,
          column_widths_formula: columnWidthFormula,
          cell_alignments: cellAlignments,
          label_overrides: tableLabelOverrides,
          ...(isScheduleBlock ? { activity_types: draftActivityTypes } : {}),
        }}
        debounceMs={300}
        withContext
      />
    </div>
  </div>
);

export default BlockLivePreviewPane;
