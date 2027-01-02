import React from "react";
import {Form, InputNumber, Row, Col} from "antd";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import {WarningAlert} from "../../components/common";
import {useCustomColumns, CustomFieldsGrid} from "../custom_columns";

const STANDARD_FIELDS = [
  {
    key: "credit_total",
    fallbackLabel: "Tổng số tín chỉ",
    isComputed: true,
  },
  {
    key: "number_theory",
    fallbackLabel: "Lý thuyết",
    isComputed: false,
    min: 0,
  },
  {
    key: "number_practice",
    fallbackLabel: "Thực hành",
    isComputed: false,
    min: 0,
  },
  {
    key: "hour_self_study",
    fallbackLabel: "Số giờ tự học",
    isComputed: false,
    min: 0,
  },
];

const EMPTY_OBJECT = {};

const CreditEditor = ({item}) => {
  const creditData = useSyllabusStore(
    (state) => state.localBlocks[item.code]?.data?.reference_data || EMPTY_OBJECT,
  );
  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);
  const labelOverrides =
    useSyllabusStore((state) => state.labelOverrides) || EMPTY_OBJECT;
  const {
    columns: creditCustomCols,
    customValues,
    updateCustomValue,
  } = useCustomColumns("credit");

  const creditLabels = labelOverrides.credit || {};

  const totalCredits =
    Number(creditData.number_theory ?? 0) +
    Number(creditData.number_practice ?? 0);

  const handleFieldChange = (fieldName, val) => {
    updateLocalBlock(item.code, {
      reference_data: {
        ...creditData,
        [fieldName]: Number(val ?? 0),
      },
    });
  };

  const renderStandardField = (field, index) => {
    const isLast = index === STANDARD_FIELDS.length - 1;
    const displayLabel = creditLabels[field.key] || field.fallbackLabel;

    return (
      <Col
        key={field.key}
        flex="1"
        className={`flex flex-col items-center justify-center text-center px-1.5 py-0.5 ${
          !isLast ? "border-r border-gray-200/70" : ""
        }`}
      >
        <div className="h-9 w-full flex items-center justify-center text-center">
          <Form.Item
            style={{
              marginBottom: 0,
              width: "100%",
              display: "flex",
              justifyContent: "center",
            }}
          >
            {field.isComputed ? (
              <InputNumber
                readOnly
                controls={false}
                style={{textAlign: "center"}}
                className="credit-value-input w-24 text-base font-semibold text-gray-800 bg-[#f8fafc] cursor-default text-center"
                value={totalCredits}
              />
            ) : (
              <InputNumber
                min={field.min ?? 0}
                controls={false}
                style={{textAlign: "center"}}
                className="credit-value-input w-24 text-base font-semibold text-gray-800 text-center"
                value={creditData[field.key] ?? 0}
                onChange={(val) => handleFieldChange(field.key, val)}
              />
            )}
          </Form.Item>
        </div>
        <div className="min-h-[18px] w-full flex items-start justify-center text-center mt-0.5">
          <span className="text-[10px] font-medium text-gray-500 uppercase tracking-wider text-center leading-tight">
            {displayLabel}
          </span>
        </div>
      </Col>
    );
  };

  return (
    <div className="credit-stat-container w-full">
      <Row
        align="stretch"
        className="w-full flex-nowrap m-0 py-2"
      >
        {STANDARD_FIELDS.map(renderStandardField)}
      </Row>

      <CustomFieldsGrid
        columns={creditCustomCols}
        customValues={customValues}
        onChange={updateCustomValue}
      />

      {totalCredits <= 0 && (
        <WarningAlert
          compact
          message="Lưu ý: Tổng số tín chỉ học phần cần lớn hơn 0 theo quy định đào tạo."
          className="mt-2"
        />
      )}
    </div>
  );
};

export default CreditEditor;
