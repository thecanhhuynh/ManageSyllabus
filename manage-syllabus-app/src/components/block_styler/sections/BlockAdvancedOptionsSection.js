import React from "react";
import { Divider, Input, InputNumber } from "antd";
import TablePaginationControls from "../controls/TablePaginationControls";
import { OptionPillGroup } from "../../common";

const NUMBERING_OPTIONS = [
  { value: "auto", label: "Có" },
  { value: "none", label: "Không" },
];

const HEADER_BOLD_OPTIONS = [
  { value: "inherit", label: "Mặc định" },
  { value: "true", label: "Đậm" },
  { value: "false", label: "Thường" },
];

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

      <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[12px] text-[#374151] font-medium">Đánh số mục:</span>
          <OptionPillGroup
            options={NUMBERING_OPTIONS}
            value={advancedConfig.numbering_mode || "auto"}
            onChange={(val) => onUpdate("numbering_mode", val)}
          />
        </div>

        <div className="flex items-center justify-between gap-2 pt-2.5 border-t border-[#e2e8f0]">
          <div className="flex flex-col">
            <span className="text-[12px] text-[#374151] font-medium">Thụt lề trái (pt):</span>
            <span className="text-[11px] text-gray-400">
              Đẩy lùi nội dung sang phải so với lề trang
            </span>
          </div>
          <InputNumber
            size="small"
            min={0}
            max={120}
            value={advancedConfig.indent_left ?? 0}
            onChange={(val) => onUpdate("indent_left", val || 0)}
            className="w-20 rounded-[7px]"
          />
        </div>
      </div>

      {isTableBlock && (
        <>
          <h4 className="text-xs font-bold uppercase text-gray-500 m-0">
            Bố cục bảng &amp; Chống vỡ trang
          </h4>
          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3 flex flex-col gap-3">
            <TablePaginationControls
              preventRowSplit={advancedConfig.prevent_row_split !== false}
              repeatTableHeader={advancedConfig.repeat_table_header !== false}
              onChangePreventRowSplit={(checked) => onUpdate("prevent_row_split", checked)}
              onChangeRepeatTableHeader={(checked) => onUpdate("repeat_table_header", checked)}
            />

            <div className="pt-2.5 border-t border-[#e2e8f0]">
              <span className="text-[12px] text-[#374151] font-medium block mb-1.5">
                In đậm tiêu đề bảng:
              </span>
              <OptionPillGroup
                columns={3}
                options={HEADER_BOLD_OPTIONS}
                value={HEADER_BOLD_VALUE(advancedConfig.table_header_bold)}
                onChange={(val) => onUpdate("table_header_bold", parseHeaderBold(val))}
              />
            </div>

            <div className="pt-2.5 border-t border-[#e2e8f0]">
              <span className="text-[12px] text-[#374151] font-medium block mb-1.5">
                Câu dẫn trước bảng:
              </span>
              <Input
                value={advancedConfig.intro_text || ""}
                onChange={(e) => onUpdate("intro_text", e.target.value)}
                placeholder="VD: Học xong môn học này, người học có khả năng"
                className="rounded-[7px] text-[12px]"
              />
            </div>

            {isCloBlock && (
              <div className="pt-2.5 border-t border-[#e2e8f0]">
                <span className="text-[12px] text-[#374151] font-medium block mb-0.5">
                  Độ rộng cột Ma trận CLO–PLO (cm):
                </span>
                <span className="text-[11px] text-gray-400 block mb-1.5">
                  Cách nhau bằng dấu cách (VD: 1.8 2.0)
                </span>
                <Input
                  value={advancedConfig.matrix_column_widths || ""}
                  onChange={(e) => onUpdate("matrix_column_widths", e.target.value)}
                  placeholder="VD: 1.8 2.0"
                  className="rounded-[7px] text-[12px]"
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
