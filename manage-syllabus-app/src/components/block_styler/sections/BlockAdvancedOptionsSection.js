import React from "react";
import { Divider, Input, InputNumber, Radio, Switch } from "antd";

const HEADER_BOLD_VALUE = (val) => {
  if (val === true) return "true";
  if (val === false) return "false";
  return "inherit";
};

const parseHeaderBold = (raw) => {
  if (raw === "true") return true;
  if (raw === "false") return false;
  return null;
};

export const BlockAdvancedOptionsSection = ({
  advancedConfig = {},
  onUpdate,
  isTableBlock = false,
  tableCode = "",
}) => {
  if (!onUpdate) return null;
  const isCloBlock = tableCode === "course_learning_outcomes";

  return (
    <div className="flex flex-col gap-3">
      <Divider className="my-2" />
      <h4 className="text-xs font-bold uppercase text-gray-500 m-0">
        Đánh số &amp; Thụt lề mục
      </h4>

      <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[12px] text-[#374151]">Đánh số tiểu mục:</span>
          <Radio.Group
            size="small"
            value={advancedConfig.numbering_mode || "auto"}
            onChange={(e) => onUpdate("numbering_mode", e.target.value)}
          >
            <Radio.Button value="auto">Tự động (1., 2.)</Radio.Button>
            <Radio.Button value="none">Ẩn số</Radio.Button>
          </Radio.Group>
        </div>

        <div className="flex items-center justify-between gap-2">
          <span className="text-[12px] text-[#374151]">Thụt lề trái (pt):</span>
          <InputNumber
            size="small"
            min={0}
            max={120}
            value={advancedConfig.indent_left ?? 0}
            onChange={(val) => onUpdate("indent_left", val || 0)}
            className="w-24"
          />
        </div>
      </div>

      {isTableBlock && (
        <>
          <h4 className="text-xs font-bold uppercase text-gray-500 m-0">
            Phân trang &amp; Tùy chọn bảng
          </h4>
          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">
                Chống cắt ngang hàng bảng (cantSplit)
              </span>
              <Switch
                size="small"
                checked={advancedConfig.prevent_row_split !== false}
                onChange={(checked) => onUpdate("prevent_row_split", checked)}
              />
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">
                Lặp tiêu đề bảng khi sang trang (tblHeader)
              </span>
              <Switch
                size="small"
                checked={advancedConfig.repeat_table_header !== false}
                onChange={(checked) => onUpdate("repeat_table_header", checked)}
              />
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">In đậm tiêu đề bảng:</span>
              <Radio.Group
                size="small"
                value={HEADER_BOLD_VALUE(advancedConfig.table_header_bold)}
                onChange={(e) =>
                  onUpdate("table_header_bold", parseHeaderBold(e.target.value))
                }
              >
                <Radio.Button value="inherit">Mặc định</Radio.Button>
                <Radio.Button value="true">Đậm</Radio.Button>
                <Radio.Button value="false">Thường</Radio.Button>
              </Radio.Group>
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">Kẻ ngang trong bảng:</span>
              <Radio.Group
                size="small"
                value={advancedConfig.inner_h_border_style || "solid"}
                onChange={(e) => onUpdate("inner_h_border_style", e.target.value)}
              >
                <Radio.Button value="solid">Nét liền</Radio.Button>
                <Radio.Button value="dashed">Nét đứt</Radio.Button>
                <Radio.Button value="dotted">Nét chấm</Radio.Button>
              </Radio.Group>
            </div>

            <div>
              <span className="text-[12px] text-[#374151] block mb-1">
                Dòng dẫn mở đầu trên bảng:
              </span>
              <Input
                size="small"
                value={advancedConfig.intro_text || ""}
                onChange={(e) => onUpdate("intro_text", e.target.value)}
                placeholder="VD: Học xong môn học này, người học có khả năng"
              />
            </div>

            {isCloBlock && (
              <div>
                <span className="text-[12px] text-[#374151] block mb-1">
                  Độ rộng cột Ma trận CLO–PLO (cm, cách nhau bằng khoảng trắng):
                </span>
                <Input
                  size="small"
                  value={advancedConfig.matrix_column_widths || ""}
                  onChange={(e) => onUpdate("matrix_column_widths", e.target.value)}
                  placeholder="VD: 1.6 1.7"
                />
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default BlockAdvancedOptionsSection;
