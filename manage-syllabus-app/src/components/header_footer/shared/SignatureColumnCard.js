import React from "react";
import {Input, Button, Popconfirm} from "antd";
import {DeleteOutlined, DownOutlined, RightOutlined} from "@ant-design/icons";
import TypographyPopover from "./TypographyPopover";

/**
 * Thẻ cấu hình một cột chữ ký trong Footer theo thiết kế Figma (dạng thẻ mở rộng khi chọn).
 */
export const SignatureColumnCard = ({
  col,
  cIdx,
  isActive = true,
  onSelect,
  canDelete,
  onUpdateTitle,
  onUpdateTitleStyle,
  onUpdateSubtitle,
  onUpdateName,
  onUpdateNameStyle,
  onDeleteColumn,
}) => {
  const primaryTitle = col.title_lines?.[0]?.text?.trim() || "Cột chữ ký";

  return (
    <div
      className={`rounded-[10px] border transition-colors bg-white ${
        isActive
          ? "border-[#1890ff]"
          : "border-[#e2e8f0] hover:border-[#1890ff]"
      }`}
    >
      {/* Clickable Summary Header matching Figma Screen 24 */}
      <div
        role="button"
        tabIndex={0}
        onClick={() => onSelect && onSelect()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && onSelect) {
            e.preventDefault();
            onSelect();
          }
        }}
        className="px-3.5 py-2.5 flex items-center justify-between gap-2 cursor-pointer select-none"
      >
        <div className="min-w-0 flex-1">
          <div className="text-[13px] font-bold text-[#1890ff] truncate">
            {`Cột ${cIdx + 1}: ${primaryTitle}`}
          </div>
        </div>
        <div className="shrink-0 flex items-center gap-1.5">
          {isActive ? (
            <DownOutlined className="text-[11px] text-[#1890ff]" />
          ) : (
            <RightOutlined className="text-[11px] text-[#9ca3af]" />
          )}
        </div>
      </div>

      {/* Expanded Edit Form */}
      {isActive && (
        <div className="px-3.5 py-3 border-t border-[#e2e8f0] bg-[#f8fafc]/60 rounded-b-[10px] flex flex-col gap-3">
          {canDelete && (
            <div className="flex items-center justify-end">
              <Popconfirm
                title="Xóa cột chữ ký này?"
                onConfirm={() => onDeleteColumn(cIdx)}
                okText="Xóa"
                cancelText="Hủy"
              >
                <Button
                  danger
                  type="text"
                  size="small"
                  icon={<DeleteOutlined />}
                  className="text-[12px] px-2"
                >
                  Xóa cột
                </Button>
              </Popconfirm>
            </div>
          )}

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Tiêu đề dòng 1 (Tiếng Việt)
            </label>
            <div className="flex gap-2 items-center">
              <Input
                value={col.title_lines?.[0]?.text || ""}
                onChange={(e) => onUpdateTitle(cIdx, 0, e.target.value)}
                placeholder="VD: TRƯỞNG KHOA"
                className="h-9 rounded-[8px] text-[13px] flex-1"
              />
              <TypographyPopover
                title="Định dạng Tiêu đề 1"
                style={col.title_lines?.[0]?.style || {}}
                defaultStyle={{
                  bold: true,
                  font_size_pt: 12,
                  alignment: "CENTER",
                }}
                onUpdate={(k, v) => onUpdateTitleStyle(cIdx, 0, k, v)}
              />
            </div>
          </div>

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Tiêu đề dòng 2 (Tiếng Anh)
            </label>
            <div className="flex gap-2 items-center">
              <Input
                value={col.title_lines?.[1]?.text || ""}
                onChange={(e) => onUpdateTitle(cIdx, 1, e.target.value)}
                placeholder="VD: DEAN OF FACULTY"
                className="h-9 rounded-[8px] text-[13px] flex-1"
              />
              <TypographyPopover
                title="Định dạng Tiêu đề 2"
                style={col.title_lines?.[1]?.style || {}}
                defaultStyle={{
                  italic: true,
                  font_size_pt: 11,
                  alignment: "CENTER",
                }}
                onUpdate={(k, v) => onUpdateTitleStyle(cIdx, 1, k, v)}
              />
            </div>
          </div>

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Ghi chú phụ dưới chức danh
            </label>
            <Input
              value={col.subtitle || ""}
              onChange={(e) => onUpdateSubtitle(cIdx, e.target.value)}
              placeholder="VD: (Ký và ghi rõ họ tên)"
              className="h-9 rounded-[8px] italic text-[13px]"
            />
          </div>

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Họ và tên người ký
            </label>
            <div className="flex gap-2 items-center">
              <Input
                value={col.name || ""}
                onChange={(e) => onUpdateName(cIdx, e.target.value)}
                placeholder="VD: TS. Nguyễn Văn A"
                className="h-9 rounded-[8px] text-[13px] flex-1"
              />
              <TypographyPopover
                title="Định dạng Họ tên"
                style={col.name_style || {}}
                defaultStyle={{
                  bold: true,
                  font_size_pt: 12,
                  alignment: "CENTER",
                }}
                onUpdate={(k, v) => onUpdateNameStyle(cIdx, k, v)}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SignatureColumnCard;
