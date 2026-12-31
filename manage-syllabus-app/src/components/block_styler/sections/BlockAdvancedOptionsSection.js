import React from "react";
import { Divider, Input, InputNumber, Radio } from "antd";
import TablePaginationControls from "../controls/TablePaginationControls";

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
        Đánh số mục &amp; Thụt lề
      </h4>

      <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[12px] text-[#374151]">Đánh số mục:</span>
          <Radio.Group
            size="small"
            value={advancedConfig.numbering_mode || "auto"}
            onChange={(e) => onUpdate("numbering_mode", e.target.value)}
          >
            <Radio.Button value="auto">Tự động đánh số</Radio.Button>
            <Radio.Button value="none">Không đánh số</Radio.Button>
          </Radio.Group>
        </div>

        <div className="flex items-center justify-between gap-2">
          <div className="flex flex-col">
            <span className="text-[12px] text-[#374151]">Thụt lề trái (pt):</span>
            <span className="text-[11px] text-gray-400">
              Đẩy dòng mục con lùi vào so với lề trái trang giấy
            </span>
          </div>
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
            Bố cục bảng &amp; Chống vỡ trang
          </h4>
          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-2.5">
            <TablePaginationControls
              preventRowSplit={advancedConfig.prevent_row_split !== false}
              repeatTableHeader={advancedConfig.repeat_table_header !== false}
              onChangePreventRowSplit={(checked) => onUpdate("prevent_row_split", checked)}
              onChangeRepeatTableHeader={(checked) => onUpdate("repeat_table_header", checked)}
            />

            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">In đậm dòng tiêu đề bảng:</span>
              <Radio.Group
                size="small"
                value={HEADER_BOLD_VALUE(advancedConfig.table_header_bold)}
                onChange={(e) =>
                  onUpdate("table_header_bold", parseHeaderBold(e.target.value))
                }
              >
                <Radio.Button value="inherit">Theo mẫu chung</Radio.Button>
                <Radio.Button value="true">Luôn in đậm</Radio.Button>
                <Radio.Button value="false">Chữ thường</Radio.Button>
              </Radio.Group>
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">Kiểu đường kẻ ngang trong bảng:</span>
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
                Câu dẫn phía trên bảng:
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
                <span className="text-[12px] text-[#374151] block mb-0.5">
                  Tỷ lệ độ rộng các cột Ma trận chuẩn đầu ra (CLO–PLO) (cm):
                </span>
                <span className="text-[11px] text-gray-400 block mb-1">
                  Nhập độ rộng từng cột cách nhau bằng dấu cách (VD: 1.8 2.0)
                </span>
                <Input
                  size="small"
                  value={advancedConfig.matrix_column_widths || ""}
                  onChange={(e) => onUpdate("matrix_column_widths", e.target.value)}
                  placeholder="VD: 1.8 2.0"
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
