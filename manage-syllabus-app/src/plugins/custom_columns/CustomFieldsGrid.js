import React from "react";
import { Col, Row, Tag } from "antd";
import {
  COLUMN_TYPE_META,
  getColumnTypeLabel,
} from "../../components/block_styler/config/blockStyleConstants";
import CustomColumnField from "./CustomColumnField";
import { resolveCustomFieldValue } from "./useCustomColumns";

const CustomFieldCard = ({ col, value, onChange }) => {
  const colLabel = col.column_label || col.label || "";
  const meta = COLUMN_TYPE_META[String(col.column_type || "text").toLowerCase()];
  const isNumber = Boolean(meta?.isNumeric);

  return (
    <Col xs={24} md={12}>
      <div className="bg-white p-2.5 rounded-lg border border-gray-200/90 shadow-2xs hover:border-blue-300 transition-all flex flex-col justify-between h-full">
        <div className="flex items-center justify-between gap-1 mb-1.5">
          <span
            className="text-xs font-semibold text-gray-700 truncate"
            title={colLabel}
          >
            {colLabel}
          </span>
          <Tag
            color={isNumber ? "blue" : "default"}
            className="text-[10px] m-0 px-1.5 py-0 leading-tight flex-shrink-0"
          >
            {getColumnTypeLabel(col.column_type)}
          </Tag>
        </div>
        <div>
          <CustomColumnField
            column={col}
            value={value}
            multiline
            size="small"
            autoSize={{ minRows: 2, maxRows: 4 }}
            placeholder={`Nhập ${colLabel.toLowerCase()}...`}
            className={
              isNumber
                ? "w-full text-sm"
                : "w-full text-xs text-gray-700 rounded-md"
            }
            onChange={(nextVal) => onChange(col.id, nextVal)}
          />
        </div>
      </div>
    </Col>
  );
};

const CustomFieldsGrid = ({
  columns = [],
  customValues = {},
  onChange,
  maxCount = 10,
}) => {
  if (!Array.isArray(columns) || columns.length === 0) return null;

  return (
    <div className="mt-3 pt-3 border-t border-gray-200/60">
      <div className="flex items-center justify-between mb-2">
        <span className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">
          {`Thông tin bổ sung (${columns.length}/${maxCount} mục)`}
        </span>
      </div>
      <Row gutter={[10, 10]}>
        {columns.map((col) => (
          <CustomFieldCard
            key={col.id || col.column_key}
            col={col}
            value={resolveCustomFieldValue(customValues, col)}
            onChange={onChange}
          />
        ))}
      </Row>
    </div>
  );
};

export default CustomFieldsGrid;
