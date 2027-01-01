import React from "react";
import { Switch } from "antd";

const TablePaginationControls = ({
  preventRowSplit = true,
  repeatTableHeader = true,
  onChangePreventRowSplit,
  onChangeRepeatTableHeader,
  layout = "stack",
}) => {
  const isGrid = layout === "grid";
  const itemClass = isGrid
    ? "flex items-center justify-between gap-2 bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] px-3 py-2"
    : "flex items-center justify-between gap-2";
  const containerClass = isGrid
    ? "grid grid-cols-1 md:grid-cols-2 gap-3"
    : "flex flex-col gap-2.5";

  return (
    <div className={containerClass}>
      <div className={itemClass}>
        <div className="flex flex-col">
          <span className="text-[12px] text-[#374151] font-medium">
            Giữ nguyên hàng khi sang trang
          </span>
          <span className="text-[11px] text-gray-400">
            Không cắt đôi hàng qua 2 trang
          </span>
        </div>
        <Switch
          size="small"
          checked={preventRowSplit}
          onChange={onChangePreventRowSplit}
        />
      </div>

      <div className={itemClass}>
        <div className="flex flex-col">
          <span className="text-[12px] text-[#374151] font-medium">
            Lặp lại tiêu đề bảng ở trang mới
          </span>
          <span className="text-[11px] text-gray-400">
            Tự lặp tiêu đề cột khi bảng sang trang
          </span>
        </div>
        <Switch
          size="small"
          checked={repeatTableHeader}
          onChange={onChangeRepeatTableHeader}
        />
      </div>
    </div>
  );
};

export default TablePaginationControls;
