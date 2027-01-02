import React from "react";
import { Input, InputNumber, Select } from "antd";

const BOOLEAN_OPTIONS = [
  { label: "Có", value: "true" },
  { label: "Không", value: "false" },
];

const renderNumberField = ({ value, onChange, placeholder, disabled, size, className }) => (
  <InputNumber
    size={size}
    disabled={disabled}
    placeholder={placeholder}
    className={className || "w-full rounded-md text-sm"}
    value={value !== "" && value !== null && value !== undefined ? Number(value) : undefined}
    onChange={(numVal) => onChange(numVal ?? 0)}
  />
);

const renderBooleanField = ({ value, onChange, placeholder, disabled, size, className }) => (
  <Select
    size={size}
    allowClear
    disabled={disabled}
    placeholder={placeholder}
    options={BOOLEAN_OPTIONS}
    className={className || "w-full"}
    value={value === "" || value === undefined || value === null ? undefined : String(value)}
    onChange={(nextVal) => onChange(nextVal ?? "")}
  />
);

const renderDateField = ({ value, onChange, placeholder, disabled, size, className }) => (
  <Input
    type="date"
    size={size}
    disabled={disabled}
    placeholder={placeholder}
    className={className || "w-full rounded-md text-sm font-normal text-gray-700"}
    value={value ?? ""}
    onChange={(e) => onChange(e.target.value)}
  />
);

const renderTextField = ({
  value,
  onChange,
  placeholder,
  disabled,
  size,
  className,
  multiline,
  autoSize,
}) => {
  if (multiline) {
    return (
      <Input.TextArea
        autoSize={autoSize || { minRows: 1, maxRows: 4 }}
        disabled={disabled}
        placeholder={placeholder}
        className={className || "w-full resize-none text-[13px]"}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }
  return (
    <Input
      size={size}
      disabled={disabled}
      placeholder={placeholder}
      className={className || "w-full rounded-md text-sm font-normal text-gray-700"}
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value)}
    />
  );
};

export const CUSTOM_FIELD_RENDERERS = {
  int: renderNumberField,
  float: renderNumberField,
  decimal: renderNumberField,
  boolean: renderBooleanField,
  date: renderDateField,
  text: renderTextField,
};

const CustomColumnField = ({
  column,
  value,
  onChange,
  disabled = false,
  multiline = false,
  autoSize,
  size,
  className,
  placeholder,
}) => {
  const colLabel = column?.column_label || column?.label || "";
  const typeKey = String(column?.column_type || "text").toLowerCase();
  const renderer = CUSTOM_FIELD_RENDERERS[typeKey] || CUSTOM_FIELD_RENDERERS.text;

  return renderer({
    value,
    onChange,
    disabled,
    multiline,
    autoSize,
    size,
    className,
    placeholder: placeholder || `Nhập ${colLabel}...`,
  });
};

export default CustomColumnField;
