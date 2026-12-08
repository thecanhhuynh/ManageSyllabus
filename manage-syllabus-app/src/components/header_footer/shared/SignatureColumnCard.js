import React from "react";
import { Input, Button, Popconfirm, Select, Tag, Tooltip } from "antd";
import {
  DeleteOutlined,
  DownOutlined,
  RightOutlined,
  QuestionCircleOutlined,
} from "@ant-design/icons";
import TypographyPopover from "./TypographyPopover";

const ROLE_OPTIONS = [
  { value: "faculty_dean", label: "Phụ trách / Trưởng Khoa (Lãnh đạo Khoa)" },
  { value: "lecturer", label: "Giảng viên biên soạn đề cương" },
  { value: "head_of_dept", label: "Trưởng bộ môn" },
  { value: "custom", label: "Tùy biến (Cố định theo người nhập)" },
];

const getRoleBadge = (roleKey) => {
  if (roleKey === "faculty_dean") return <Tag color="blue" className="whitespace-nowrap m-0 rounded-[6px]">Lãnh đạo Khoa</Tag>;
  if (roleKey === "lecturer") return <Tag color="green" className="whitespace-nowrap m-0 rounded-[6px]">Giảng viên</Tag>;
  if (roleKey === "head_of_dept") return <Tag color="orange" className="whitespace-nowrap m-0 rounded-[6px]">Trưởng bộ môn</Tag>;
  return <Tag color="default" className="whitespace-nowrap m-0 rounded-[6px]">Tùy biến</Tag>;
};

const getRoleShortLabel = (roleKey) => {
  if (roleKey === "faculty_dean") return "Lãnh đạo Khoa";
  if (roleKey === "lecturer") return "Giảng viên biên soạn";
  if (roleKey === "head_of_dept") return "Trưởng bộ môn";
  return "Cột tùy biến";
};

const getRoleSummary = (roleKey) => {
  if (roleKey === "faculty_dean") return "Hiển thị chữ ký số khi Lãnh đạo Khoa phê duyệt";
  if (roleKey === "lecturer") return "Tự động chèn chữ ký số & họ tên Giảng viên";
  if (roleKey === "head_of_dept") return "Tự động chèn chữ ký số Trưởng bộ môn";
  return "Cố định theo nội dung nhập thủ công";
};

const getRoleHint = (roleKey) => {
  if (roleKey === "faculty_dean") {
    return "Khi duyệt/xuất file, hệ thống sẽ tự động điền tên và chữ ký của Lãnh đạo Khoa.";
  }
  if (roleKey === "lecturer") {
    return "Khi xuất file, hệ thống sẽ tự động điền tên và chữ ký của Giảng viên biên soạn.";
  }
  if (roleKey === "head_of_dept") {
    return "Khi xuất file, hệ thống sẽ tự động điền tên và chữ ký của Trưởng bộ môn.";
  }
  return "Tên và thông tin chữ ký được cố định theo nội dung nhập bên dưới.";
};

const buildStyleSummary = (style) => {
  const size = style?.font_size_pt || 12;
  const weight = style?.bold === false ? "Thường" : "Đậm";
  return `Cỡ ${size}pt ${weight}`;
};

/**
 * Thẻ cấu hình một cột chữ ký trong Footer theo thiết kế Figma (dạng thẻ mở rộng khi chọn).
 */
export const SignatureColumnCard = ({
  col,
  cIdx,
  isActive = true,
  onSelect,
  canDelete,
  onUpdateRole,
  onUpdateTitle,
  onUpdateTitleStyle,
  onUpdateSubtitle,
  onUpdateName,
  onUpdateNameStyle,
  onDeleteColumn,
}) => {
  const currentRole = col.role_key || "custom";
  const isCustom = currentRole === "custom";
  const primaryTitle = col.title_lines?.[0]?.text?.trim() || getRoleShortLabel(currentRole);
  const subtitleSummary = `${getRoleSummary(currentRole)} • ${buildStyleSummary(col.title_lines?.[0]?.style)}`;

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
          <div className="text-[12px] text-[#6b7280] mt-0.5 truncate">
            {subtitleSummary}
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
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              {getRoleBadge(currentRole)}
              <Tooltip title={getRoleHint(currentRole)}>
                <QuestionCircleOutlined className="text-[#9ca3af] hover:text-[#1890ff] text-[13px] cursor-help" />
              </Tooltip>
            </div>
            {canDelete && (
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
            )}
          </div>

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Vai trò chữ ký (Gán tự động)
            </label>
            <Select
              className="w-full"
              value={currentRole}
              options={ROLE_OPTIONS}
              onChange={(val) => onUpdateRole && onUpdateRole(cIdx, val)}
            />
          </div>

          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Tiêu đề dòng 1 (Tiếng Việt)
            </label>
            <div className="flex gap-2 items-center">
              <Input
                value={col.title_lines?.[0]?.text || ""}
                onChange={(e) => onUpdateTitle(cIdx, 0, e.target.value)}
                placeholder="VD: TRƯỞNG KHOA"
                className="h-9 rounded-[8px] font-medium text-[13px] flex-1"
              />
              <TypographyPopover
                title="Định dạng Tiêu đề 1"
                style={col.title_lines?.[0]?.style || {}}
                defaultStyle={{ bold: true, font_size_pt: 12, alignment: "CENTER" }}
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
                defaultStyle={{ italic: true, font_size_pt: 11, alignment: "CENTER" }}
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
              {isCustom ? "Họ và tên người ký (Cố định)" : "Họ và tên người ký (Mẫu preview)"}
            </label>
            <div className="flex gap-2 items-center">
              <Input
                value={col.name || ""}
                onChange={(e) => onUpdateName(cIdx, e.target.value)}
                placeholder={isCustom ? "VD: TS. Nguyễn Văn A" : "VD: TS. Nguyễn Văn A (Mẫu hiển thị)"}
                className="h-9 rounded-[8px] font-medium text-[13px] flex-1"
              />
              <TypographyPopover
                title="Định dạng Họ tên"
                style={col.name_style || {}}
                defaultStyle={{ bold: true, font_size_pt: 12, alignment: "CENTER" }}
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
