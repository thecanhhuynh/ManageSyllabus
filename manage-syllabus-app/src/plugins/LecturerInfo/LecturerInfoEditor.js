import React from "react";
import { Col, Input, Row } from "antd";
import { useSyllabusStore } from "../../store/useSyllabusStore";
import {
  useCustomColumns,
  CustomColumnField,
  CustomFieldsGrid,
  resolveCustomFieldValue,
} from "../custom_columns";

const EMPTY_OBJECT = {};
const SINGLE_ROW_MAX_ITEMS = 6;
const EMPTY_FIELD_PLACEHOLDER = "Chưa cập nhật";

const buildStandardFields = (labels) => [
  { key: "first_name", label: labels.col_fullname || "Họ và tên đệm", bold: true },
  { key: "last_name", label: labels.col_name || "Tên", bold: true },
  { key: "email", label: labels.col_email || "Thư điện tử" },
  { key: "faculty", label: labels.col_workplace || "Khoa / Đơn vị" },
  { key: "room", label: labels.col_room || "Phòng làm việc" },
];

const LecturerInfoEditor = ({ item }) => {
  const labelOverrides =
    useSyllabusStore((state) => state.labelOverrides) || EMPTY_OBJECT;
  const labels = labelOverrides.lecturer_info || EMPTY_OBJECT;
  const {
    columns: lecturerCustomCols,
    customValues,
    updateCustomValue,
  } = useCustomColumns("lecturer_info");
  const lecturerData = useSyllabusStore(
    (state) =>
      state.localBlocks[item.code]?.data?.reference_data || EMPTY_OBJECT,
  );

  const standardFields = buildStandardFields(labels);
  const totalItems = standardFields.length + lecturerCustomCols.length;
  const shouldSplitGrid = totalItems > SINGLE_ROW_MAX_ITEMS;
  const inlineCustomCols = shouldSplitGrid ? [] : lecturerCustomCols;
  const splitCustomCols = shouldSplitGrid ? lecturerCustomCols : [];
  const topRowCount = standardFields.length + inlineCustomCols.length;

  const renderStandardField = (field, index) => {
    const isLast = index === topRowCount - 1;
    const rawVal = String(lecturerData[field.key] ?? "").trim();

    return (
      <Col
        key={field.key}
        flex="1"
        className={`flex flex-col items-center justify-center text-center px-2 py-0.5 min-w-0 ${
          !isLast ? "border-r border-gray-200/70" : ""
        }`}
      >
        <div className="min-h-[36px] w-full flex items-center justify-center text-center">
          <Input
            readOnly
            variant="borderless"
            value={rawVal}
            placeholder={EMPTY_FIELD_PLACEHOLDER}
            title={rawVal || EMPTY_FIELD_PLACEHOLDER}
            className={`p-0 text-center text-[14px] bg-transparent cursor-default ${
              field.bold
                ? "font-semibold text-gray-800"
                : "font-medium text-gray-700"
            }`}
          />
        </div>
        <div className="min-h-[18px] w-full flex items-start justify-center text-center mt-0.5">
          <span className="text-[10px] font-medium text-gray-500 uppercase tracking-wider text-center leading-tight">
            {field.label}
          </span>
        </div>
      </Col>
    );
  };

  const renderInlineCustomField = (col, offsetIndex) => {
    const isLast = standardFields.length + offsetIndex === topRowCount - 1;
    const colLabel = col.column_label || col.label || "";
    const val = resolveCustomFieldValue(customValues, col);

    return (
      <Col
        key={col.id || col.column_key}
        flex="1"
        className={`flex flex-col items-center justify-center text-center px-2 py-0.5 min-w-0 ${
          !isLast ? "border-r border-gray-200/70" : ""
        }`}
      >
        <div className="min-h-[36px] w-full flex items-center justify-center">
          <CustomColumnField
            column={col}
            value={val}
            size="small"
            placeholder={`Nhập ${colLabel.toLowerCase()}...`}
            className="w-full max-w-[160px] text-xs text-gray-700 rounded-md"
            onChange={(nextVal) => updateCustomValue(col.id, nextVal)}
          />
        </div>
        <div className="min-h-[18px] w-full flex items-start justify-center text-center mt-0.5">
          <span className="text-[10px] font-medium text-gray-500 uppercase tracking-wider text-center leading-tight">
            {colLabel}
          </span>
        </div>
      </Col>
    );
  };

  return (
    <div className="lecturer-stat-container w-full">
      <Row align="stretch" className="w-full flex-nowrap m-0 py-2">
        {standardFields.map(renderStandardField)}
        {inlineCustomCols.map(renderInlineCustomField)}
      </Row>

      <CustomFieldsGrid
        columns={splitCustomCols}
        customValues={customValues}
        onChange={updateCustomValue}
      />
    </div>
  );
};

export default LecturerInfoEditor;
