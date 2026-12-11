import React from "react";
import { Button, Input, Popconfirm } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import TypographyPopover from "./TypographyPopover";

/**
 * Danh sách các dòng văn bản cấu hình (tiêu ngữ, tiêu đề) phẳng, gọn gàng theo thiết kế Figma.
 */
export const TextLineListCard = ({
  title,
  lines = [],
  placeholderPrefix = "Dòng",
  defaultStyle = {},
  onAddLine,
  onUpdateText,
  onUpdateStyle,
  onRemoveLine,
}) => (
  <div className="flex flex-col gap-2">
    <div className="flex items-center justify-between">
      <span className="text-[13px] font-semibold text-[#1f2937]">{title}</span>
      <Button
        size="small"
        type="text"
        icon={<PlusOutlined />}
        onClick={onAddLine}
        className="text-[12px] font-medium text-[#1890ff] hover:bg-[#eff6ff] px-2"
      >
        Thêm dòng
      </Button>
    </div>

    <div className="flex flex-col gap-2">
      {lines.map((line, idx) => (
        <div key={line.id || idx} className="flex gap-2 items-center">
          <Input
            value={line.text}
            onChange={(e) => onUpdateText(idx, e.target.value)}
            placeholder={`${placeholderPrefix} ${idx + 1}`}
            className="flex-1 h-9 rounded-[8px] text-[13px] border-[#e2e8f0]"
          />
          <TypographyPopover
            title={`Định dạng ${placeholderPrefix} ${idx + 1}`}
            style={line.style || {}}
            defaultStyle={defaultStyle}
            onUpdate={(k, v) => onUpdateStyle(idx, k, v)}
          />
          {lines.length > 1 && (
            <Popconfirm
              title={`Xóa ${placeholderPrefix.toLowerCase()} này?`}
              onConfirm={() => onRemoveLine(idx)}
              okText="Xóa"
              cancelText="Hủy"
            >
              <Button
                danger
                type="text"
                icon={<DeleteOutlined />}
                size="small"
                className="hover:bg-red-50"
              />
            </Popconfirm>
          )}
        </div>
      ))}
      {lines.length === 0 && (
        <p className="text-[12px] text-[#9ca3af] italic m-0">Chưa có dòng nào.</p>
      )}
    </div>
  </div>
);

export default TextLineListCard;
