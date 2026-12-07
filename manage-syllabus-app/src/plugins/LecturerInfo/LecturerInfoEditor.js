import React from "react";
import {Input} from "antd";
import {useSyllabusStore} from "../../store/useSyllabusStore";

const EMPTY_OBJECT = {};
const EMPTY_ARRAY = [];

/**
 * Hiển thị bảng ngang thông tin Giảng viên phụ trách (cố định cột đầu bên trái khi cuộn ngang
 * nếu có nhiều cột tùy biến) cùng thanh cuộn mảnh đồng bộ Figma.
 */
const LecturerInfoEditor = ({item}) => {
  const labelOverrides =
    useSyllabusStore((state) => state.labelOverrides) || EMPTY_OBJECT;
  const labels = labelOverrides.lecturer_info || EMPTY_OBJECT;
  const customColumns =
    useSyllabusStore((state) => state.customColumns) || EMPTY_ARRAY;
  const customValues =
    useSyllabusStore((state) => state.customValues) || EMPTY_OBJECT;
  const updateCustomValue = useSyllabusStore(
    (state) => state.updateCustomValue,
  );
  const lecturerData = useSyllabusStore(
    (state) =>
      state.localBlocks[item.code]?.data?.reference_data || EMPTY_OBJECT,
  );

  const lecturerCustomCols = customColumns.filter(
    (col) => col.table_code === "lecturer_info" && col.is_active !== false,
  );

  const lecturerFields = [
    {
      key: "first_name",
      label: labels.col_fullname || "Họ và tên đệm",
      bold: true,
      sticky: true,
      minWidth: "min-w-[160px]",
    },
    {
      key: "last_name",
      label: labels.col_name || "Tên",
      bold: true,
      minWidth: "min-w-[110px]",
    },
    {
      key: "email",
      label: labels.col_email || "Email",
      minWidth: "min-w-[200px]",
    },
    {
      key: "faculty",
      label: labels.col_workplace || "Khoa / Đơn vị",
      minWidth: "min-w-[180px]",
    },
    {
      key: "room",
      label: labels.col_room || "Phòng làm việc",
      placeholder: "Chưa cập nhật",
      minWidth: "min-w-[160px]",
    },
  ];

  const getStickyHeaderClass = (isSticky) =>
    isSticky
      ? "sticky left-0 z-10 bg-[#f1f5f9] shadow-[2px_0_4px_rgba(15,23,42,0.05)]"
      : "";

  const getStickyCellClass = (isSticky) =>
    isSticky
      ? "sticky left-0 z-10 bg-white shadow-[2px_0_4px_rgba(15,23,42,0.05)]"
      : "";

  return (
    <div className="w-full overflow-x-auto custom-thin-scrollbar border border-[#e2e8f0] rounded-[8px] bg-white">
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className="bg-[#f1f5f9] border-b border-[#e2e8f0]">
            {lecturerFields.map((field) => (
              <th
                key={field.key}
                className={`px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0] last:border-r-0 ${field.minWidth} ${getStickyHeaderClass(field.sticky)}`}
              >
                {field.label}
              </th>
            ))}
            {lecturerCustomCols.map((col) => (
              <th
                key={col.id}
                className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0] last:border-r-0 min-w-[180px]"
              >
                {col.column_label || col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="bg-white">
            {lecturerFields.map((field) => (
              <td
                key={field.key}
                className={`px-4 py-3 border-r border-[#e2e8f0] last:border-r-0 align-middle ${field.minWidth} ${getStickyCellClass(field.sticky)}`}
              >
                <Input
                  readOnly
                  variant="borderless"
                  value={lecturerData[field.key] ?? ""}
                  placeholder={field.placeholder || "—"}
                  className={`p-0 text-[14px] bg-transparent ${
                    field.bold
                      ? "font-semibold text-[#1f2937]"
                      : "font-normal text-[#374151]"
                  }`}
                />
              </td>
            ))}
            {lecturerCustomCols.map((col) => {
              const colLabel = col.column_label || col.label || "";
              const val = customValues[col.id] ?? col.default_value ?? "";
              return (
                <td
                  key={col.id}
                  className="px-3 py-2 border-r border-[#e2e8f0] last:border-r-0 align-middle min-w-[180px]"
                >
                  <Input
                    placeholder={`Nhập ${colLabel}...`}
                    value={val}
                    onChange={(e) => updateCustomValue(col.id, e.target.value)}
                    className="rounded-md text-[14px] text-[#1f2937]"
                  />
                </td>
              );
            })}
          </tr>
        </tbody>
      </table>
    </div>
  );
};

export default LecturerInfoEditor;
