import React, { useEffect, useMemo, useState, memo } from "react";
import { Input, Button, InputNumber, Tooltip, Dropdown } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import { CloTagSelector } from "../../components/common";
import { useSyllabusStore } from "../../store/useSyllabusStore";
import {
  useCustomColumns,
  CustomColumnField,
  buildCustomValueKey,
  resolveCustomFieldValue,
} from "../custom_columns";

const { TextArea } = Input;
const EMPTY_ARRAY = [];
const EMPTY_OBJECT = {};

const ENGLISH_SUFFIX_REGEX =
  /\s*(?:\/|\n|\r|\b(?:Assessment\s+methods?|Assessment\s+time|Type\s+of\s+assessment|Weight\s*%?|CLOs?)\b|\((?:Formative|Midterm|Summative)\)).*$/i;

export const formatVietnameseAssessmentLabel = (rawLabel, fallback) => {
  const raw = String(rawLabel || "").trim();
  if (!raw) return fallback;
  const cleaned = raw.replace(ENGLISH_SUFFIX_REGEX, "").trim();
  return cleaned || fallback;
};

const buildCloOptions = (rawCloData) => {
  const options = [];
  (rawCloData || []).forEach((co, coIdx) => {
    (co.clos || []).forEach((clo, cloIdx) => {
      if (!clo.id && !clo.content) return;
      const cloCode = `CLO${coIdx + 1}.${cloIdx + 1}`;
      options.push({
        label: (
          <div className="flex flex-col border-b border-gray-50 pb-1">
            <span className="font-bold text-[#1890ff] text-xs">{cloCode}</span>
            <Tooltip title={clo.content}>
              <span className="text-gray-500 text-xs truncate max-w-[250px]">
                {clo.content || "Chưa có nội dung"}
              </span>
            </Tooltip>
          </div>
        ),
        value: clo.id || `${coIdx}-${cloIdx}`,
        tagLabel: cloCode,
      });
    });
  });
  return options;
};

const WeightStatusBanner = ({ grandTotalWeight }) => {
  const isValid = grandTotalWeight === 100;
  const isExceeded = grandTotalWeight > 100;

  let containerClass = "bg-[#fffbeb] border-[#f59e0b]";
  let textClass = "text-[#d97706]";
  let badgeClass = "border-[#f59e0b] text-[#d97706]";
  let badgeText = `Còn thiếu ${100 - grandTotalWeight}%`;

  if (isValid) {
    containerClass = "bg-[#f0fdf4] border-[#16a34a]";
    textClass = "text-[#16a34a]";
    badgeClass = "border-[#16a34a] text-[#16a34a]";
    badgeText = "Hợp lệ ✓";
  } else if (isExceeded) {
    containerClass = "bg-[#fef2f2] border-[#ef4444]";
    textClass = "text-[#ef4444]";
    badgeClass = "border-[#ef4444] text-[#ef4444]";
    badgeText = `Vượt quá ${grandTotalWeight - 100}%`;
  }

  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 rounded-[10px] border ${containerClass}`}
    >
      <span className={`text-[13px] font-bold ${textClass}`}>
        Tổng tỷ lệ trọng số: {grandTotalWeight}% / 100%
      </span>
      <span
        className={`text-[12px] font-semibold px-3 py-0.5 rounded-full bg-white border ${badgeClass}`}
      >
        {badgeText}
      </span>
    </div>
  );
};

const AssessmentMethodRow = ({
  method,
  methodIdx,
  cloOptions,
  assessmentCustomCols,
  customValues,
  updateCustomValue,
  readOnly,
  onUpdateField,
  onUpdateClos,
  onRemove,
}) => {
  const selectedCloIds = (method.course_learning_outcomes || []).map((clo) =>
    typeof clo === "object" ? clo.id : clo,
  );
  const rowId = method.id || method.temp_id || `method_${methodIdx}`;

  return (
    <tr className="border-b border-[#e2e8f0] hover:bg-[#f8fafc] transition-colors">
      <td className="px-3 py-2 align-top min-w-[280px] border-r border-[#e2e8f0]">
        <TextArea
          autoSize={{ minRows: 1, maxRows: 6 }}
          placeholder="VD: Chuyên cần & Bài tập thực hành trên lớp..."
          value={method.name ?? ""}
          disabled={readOnly}
          onChange={(e) => onUpdateField("name", e.target.value)}
          className="w-full resize-none text-[14px] text-[#1f2937] leading-relaxed"
        />
      </td>
      <td className="px-3 py-2 align-top min-w-[160px] w-[190px] border-r border-[#e2e8f0]">
        <TextArea
          autoSize={{ minRows: 1, maxRows: 4 }}
          placeholder="VD: Suốt học phần / 60 phút"
          value={method.time ?? ""}
          disabled={readOnly}
          onChange={(e) => onUpdateField("time", e.target.value)}
          className="w-full resize-none text-[13px] text-[#4b5563] leading-relaxed"
        />
      </td>
      <td className="px-3 py-2.5 align-top min-w-[230px] border-r border-[#e2e8f0]">
        <CloTagSelector
          selectedIds={selectedCloIds}
          options={cloOptions}
          disabled={readOnly}
          placeholder="+ Chuẩn đầu ra"
          onChange={onUpdateClos}
        />
      </td>
      <td className="px-3 py-2.5 align-top w-[112px] border-r border-[#e2e8f0]">
        <InputNumber
          min={0}
          max={100}
          suffix="%"
          value={method.weight ?? 0}
          disabled={readOnly}
          onChange={(val) => onUpdateField("weight", Number(val || 0))}
          className="w-[86px] rounded-md text-[14px] font-medium"
        />
      </td>
      {assessmentCustomCols.map((col) => {
        const valKey = buildCustomValueKey(col.id, rowId);
        const val = resolveCustomFieldValue(customValues, col, rowId);
        return (
          <td
            key={col.id}
            className="px-3 py-2 align-top min-w-[150px] border-r border-[#e2e8f0]"
          >
            <CustomColumnField
              column={col}
              value={val}
              multiline
              disabled={readOnly}
              onChange={(nextVal) => updateCustomValue(valKey, nextVal)}
            />
          </td>
        );
      })}
      <td className="px-3 py-2.5 align-top whitespace-nowrap text-center w-[96px]">
        {!readOnly && (
          <Button
            type="text"
            size="small"
            danger
            icon={<DeleteOutlined />}
            onClick={onRemove}
            className="hover:bg-red-50 font-medium"
          >
            Xóa
          </Button>
        )}
      </td>
    </tr>
  );
};

const AssessmentEditor = ({ item, readOnly = false }) => {
  const [typeAssessments, setTypeAssessments] = useState([]);
  const referenceData = useSyllabusStore(
    (state) =>
      state.localBlocks[item.code]?.data?.reference_data || EMPTY_ARRAY,
  );
  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);
  const labelOverrides =
    useSyllabusStore((state) => state.labelOverrides) || EMPTY_OBJECT;
  const labels = labelOverrides.assessment_method || EMPTY_OBJECT;
  const {
    columns: assessmentCustomCols,
    customValues,
    updateCustomValue,
  } = useCustomColumns("assessment_method");

  useEffect(() => {
    let active = true;
    const loadTypes = async () => {
      try {
        const res = await authApis().get(endpoints["type-assessments"]);
        if (!active) return;
        const list = Array.isArray(res.data) ? res.data : res.data?.results || [];
        setTypeAssessments(list);
      } catch {
        if (active) setTypeAssessments([]);
      }
    };
    loadTypes();
    return () => {
      active = false;
    };
  }, []);

  const rawCloData = useSyllabusStore((state) => {
    const targetBlock = Object.values(state.localBlocks).find(
      (b) => b.data?.code === "course_learning_outcomes",
    );
    return targetBlock?.data?.reference_data || EMPTY_ARRAY;
  });

  const cloOptions = useMemo(() => buildCloOptions(rawCloData), [rawCloData]);

  const availableTypeGroups = useMemo(() => {
    const existingIds = new Set(
      (referenceData || []).map((g) => Number(g?.type_assessment?.id)),
    );
    return typeAssessments.filter((ta) => !existingIds.has(Number(ta.id)));
  }, [typeAssessments, referenceData]);

  const grandTotalWeight = useMemo(
    () =>
      (referenceData || []).reduce((sum, group) => {
        const methods = group?.assessment_methods || [];
        return (
          sum +
          methods.reduce(
            (mSum, method) => mSum + (Number(method?.weight) || 0),
            0,
          )
        );
      }, 0),
    [referenceData],
  );

  const handleAddTypeGroup = (typeAssessment) => {
    if (readOnly || !typeAssessment?.id) return;
    const alreadyExists = (referenceData || []).some(
      (g) => Number(g?.type_assessment?.id) === Number(typeAssessment.id),
    );
    if (alreadyExists) return;
    const nextData = [
      ...(referenceData || []),
      {
        id: null,
        type_assessment: { id: typeAssessment.id, name: typeAssessment.name },
        assessment_methods: [
          {
            temp_id: `tmp_${Date.now()}`,
            name: "",
            time: "",
            weight: 0,
            course_learning_outcomes: [],
          },
        ],
      },
    ];
    updateLocalBlock(item.code, { reference_data: nextData });
  };

  const handleAddMethodToGroup = (groupIdx) => {
    if (readOnly || !referenceData[groupIdx]) return;
    const nextData = [...referenceData];
    const targetGroup = nextData[groupIdx];
    const nextMethods = [
      ...(targetGroup.assessment_methods || []),
      {
        temp_id: `tmp_${Date.now()}`,
        name: "",
        time: "",
        weight: 0,
        course_learning_outcomes: [],
      },
    ];
    nextData[groupIdx] = { ...targetGroup, assessment_methods: nextMethods };
    updateLocalBlock(item.code, { reference_data: nextData });
  };

  const handleUpdateMethod = (groupIdx, methodIdx, updater) => {
    if (readOnly) return;
    const nextData = [...referenceData];
    const targetGroup = nextData[groupIdx];
    const nextMethods = [...(targetGroup?.assessment_methods || [])];
    nextMethods[methodIdx] = updater(nextMethods[methodIdx]);
    nextData[groupIdx] = { ...targetGroup, assessment_methods: nextMethods };
    updateLocalBlock(item.code, { reference_data: nextData });
  };

  const handleRemoveMethod = (groupIdx, methodIdx) => {
    if (readOnly) return;
    const nextData = [...referenceData];
    const targetGroup = nextData[groupIdx];
    const nextMethods = (targetGroup?.assessment_methods || []).filter(
      (_, idx) => idx !== methodIdx,
    );
    nextData[groupIdx] = { ...targetGroup, assessment_methods: nextMethods };
    updateLocalBlock(item.code, { reference_data: nextData });
  };

  const totalColCount = 5 + assessmentCustomCols.length;
  const colMethodLabel = formatVietnameseAssessmentLabel(labels.col_method, "Bài đánh giá");
  const colTimeLabel = formatVietnameseAssessmentLabel(labels.col_time, "Thời điểm");
  const colCloLabel = formatVietnameseAssessmentLabel(labels.col_clo, "Chuẩn đầu ra (CLO)");
  const colWeightLabel = formatVietnameseAssessmentLabel(labels.col_weight, "Tỷ lệ (%)");

  const addGroupMenuItems = availableTypeGroups.map((ta) => ({
    key: String(ta.id),
    label: formatVietnameseAssessmentLabel(ta.name, ta.name),
    onClick: () => handleAddTypeGroup(ta),
  }));

  return (
    <div className="w-full flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex-1 min-w-[260px]">
          <WeightStatusBanner grandTotalWeight={grandTotalWeight} />
        </div>
        {!readOnly && availableTypeGroups.length > 0 && (
          <Dropdown menu={{ items: addGroupMenuItems }} trigger={["click"]}>
            <Button type="primary" ghost icon={<PlusOutlined />}>
              Thêm thành phần đánh giá
            </Button>
          </Dropdown>
        )}
      </div>

      <div className="w-full overflow-x-auto custom-thin-scrollbar border border-[#e2e8f0] rounded-[8px] bg-white">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="bg-[#f1f5f9] border-b border-[#e2e8f0]">
              <th className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0]">
                {colMethodLabel}
              </th>
              <th className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0]">
                {colTimeLabel}
              </th>
              <th className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0]">
                {colCloLabel}
              </th>
              <th className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0]">
                {colWeightLabel}
              </th>
              {assessmentCustomCols.map((col) => (
                <th
                  key={col.id}
                  className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap border-r border-[#e2e8f0]"
                >
                  {col.column_label}
                </th>
              ))}
              <th className="px-4 py-3 text-[13px] font-bold text-[#6b7280] whitespace-nowrap text-center">
                Thao tác
              </th>
            </tr>
          </thead>
          <tbody>
            {(referenceData || []).length === 0 ? (
              <tr>
                <td
                  colSpan={totalColCount}
                  className="px-4 py-8 text-center text-[13px] text-[#6b7280]"
                >
                  <div className="flex flex-col items-center gap-3">
                    <span>Chưa có thành phần đánh giá nào.</span>
                    {!readOnly && availableTypeGroups.length > 0 && (
                      <div className="flex flex-wrap items-center justify-center gap-2">
                        {availableTypeGroups.map((ta) => (
                          <Button
                            key={ta.id}
                            type="primary"
                            ghost
                            size="small"
                            icon={<PlusOutlined />}
                            onClick={() => handleAddTypeGroup(ta)}
                          >
                            {formatVietnameseAssessmentLabel(ta.name, ta.name)}
                          </Button>
                        ))}
                      </div>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              (referenceData || []).map((group, groupIdx) => {
                const rawGroupName =
                  group?.type_assessment?.name || `Thành phần ${groupIdx + 1}`;
                const groupName = formatVietnameseAssessmentLabel(
                  rawGroupName,
                  rawGroupName,
                );
                const methods = group?.assessment_methods || EMPTY_ARRAY;
                const groupWeight = methods.reduce(
                  (sum, m) => sum + (Number(m?.weight) || 0),
                  0,
                );

                return (
                  <React.Fragment
                    key={group?.type_assessment?.id || `group_${groupIdx}`}
                  >
                    <tr className="bg-[#f8fafc] border-b border-[#e2e8f0]">
                      <td colSpan={totalColCount} className="px-4 py-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            <span className="text-[13px] font-bold text-[#1890ff]">
                              {groupName}
                            </span>
                            <span
                              className={`text-[12px] font-semibold px-2.5 py-0.5 rounded-full ${
                                groupWeight > 0
                                  ? "bg-[#eff6ff] text-[#1890ff]"
                                  : "bg-slate-200/70 text-[#6b7280]"
                              }`}
                            >
                              Tổng: {groupWeight}%
                            </span>
                          </div>
                          {!readOnly && (
                            <Button
                              type="primary"
                              ghost
                              size="small"
                              icon={<PlusOutlined />}
                              onClick={() => handleAddMethodToGroup(groupIdx)}
                              className="rounded-md font-medium"
                            >
                              Thêm bài đánh giá
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>

                    {methods.length === 0 ? (
                      <tr className="border-b border-[#e2e8f0]">
                        <td
                          colSpan={totalColCount}
                          className="px-4 py-4 text-center text-[13px] text-[#9ca3af] italic"
                        >
                          Chưa có bài đánh giá trong thành phần này.
                        </td>
                      </tr>
                    ) : (
                      methods.map((method, methodIdx) => (
                        <AssessmentMethodRow
                          key={`${groupIdx}_${method.id || method.temp_id || methodIdx}`}
                          method={method}
                          methodIdx={methodIdx}
                          cloOptions={cloOptions}
                          assessmentCustomCols={assessmentCustomCols}
                          customValues={customValues}
                          updateCustomValue={updateCustomValue}
                          readOnly={readOnly}
                          onUpdateField={(field, val) =>
                            handleUpdateMethod(groupIdx, methodIdx, (m) => ({
                              ...m,
                              [field]: val,
                            }))
                          }
                          onUpdateClos={(selectedIds) =>
                            handleUpdateMethod(groupIdx, methodIdx, (m) => ({
                              ...m,
                              course_learning_outcomes: (selectedIds || []).map(
                                (id) => ({ id }),
                              ),
                            }))
                          }
                          onRemove={() => handleRemoveMethod(groupIdx, methodIdx)}
                        />
                      ))
                    )}
                  </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default memo(AssessmentEditor);
