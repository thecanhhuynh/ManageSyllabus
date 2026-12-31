import React from "react";
import { Alert, Button } from "antd";
import { FileOutlined, SwapOutlined } from "@ant-design/icons";

const ORIENTATION_OPTIONS = [
  { label: "Tự động", value: "auto" },
  { label: "Khổ dọc", value: "portrait" },
  { label: "Khổ ngang", value: "landscape" },
];

const WIDE_TABLE_COL_THRESHOLD = 10;
const COMPACT_COL_THRESHOLD = 12;

export const PageOrientationSection = ({
  value = "auto",
  onChange,
  colCount = 0,
  isScheduleBlock = false,
}) => {
  const effectiveLandscape =
    value === "landscape" ||
    (value === "auto" && (isScheduleBlock || colCount >= WIDE_TABLE_COL_THRESHOLD));

  const showPortraitWarning =
    value === "portrait" && colCount >= WIDE_TABLE_COL_THRESHOLD;
  const showCompactInfo = effectiveLandscape && colCount >= COMPACT_COL_THRESHOLD;

  return (
    <div className="bg-gray-50/90 p-3 rounded-lg border border-gray-200 space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-gray-700 flex items-center gap-1.5">
          {effectiveLandscape ? (
            <SwapOutlined className="text-blue-600" />
          ) : (
            <FileOutlined className="text-blue-600" />
          )}
          Hướng trang giấy
        </span>
        <span className="text-[11px] text-gray-500">
          {effectiveLandscape ? "Khổ ngang (A4)" : "Khổ dọc (A4)"}
        </span>
      </div>
      <div className="text-[11px] text-gray-500 leading-snug">
        Chọn khổ ngang khi bảng có nhiều cột để nội dung hiển thị rộng rãi, không bị ép chữ.
      </div>

      <div className="grid grid-cols-3 gap-2 w-full">
        {ORIENTATION_OPTIONS.map((opt) => {
          const isSelected = value === opt.value;
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChange?.(opt.value)}
              className={`py-1.5 text-[13px] rounded-[8px] transition-colors text-center cursor-pointer select-none flex items-center justify-center gap-1 ${
                isSelected
                  ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                  : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
              }`}
            >
              <span>{opt.label}</span>
            </button>
          );
        })}
      </div>

      {showPortraitWarning && (
        <Alert
          type="warning"
          showIcon
          className="text-xs"
          title={`Bảng có ${colCount} cột — khổ dọc sẽ rất hẹp.`}
          action={
            <Button
              size="small"
              type="primary"
              onClick={() => onChange?.("landscape")}
            >
              Xoay ngang
            </Button>
          }
        />
      )}

      {showCompactInfo && (
        <div className="text-[11px] text-blue-700 bg-blue-50 border border-blue-100 rounded px-2.5 py-1.5 leading-relaxed">
          Bảng có {colCount} cột — tự động co giãn vừa khít 100% khổ ngang và tối ưu lề ô để không tràn lề.
        </div>
      )}
    </div>
  );
};

export default PageOrientationSection;
