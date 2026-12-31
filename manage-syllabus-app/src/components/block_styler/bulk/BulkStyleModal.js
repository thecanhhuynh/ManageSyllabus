import React, { useState, useEffect, useMemo } from "react";
import {
  Modal,
  Form,
  Radio,
  Checkbox,
  Button,
  Tag,
  Alert,
  Spin,
  message,
} from "antd";
import { UndoOutlined } from "@ant-design/icons";
import BlockService from "../../../services/blockService";
import { getApiErrorMessage } from "../../../utils/apiMessage";
import TemplateStyleService from "../../../services/templateStyleService";
import StyleControls, { SpacingControls, ParagraphLayoutControls } from "../controls/StyleControls";
import TablePaginationControls from "../controls/TablePaginationControls";
import {
  BULK_SCOPE_LIST,
  BULK_ACTION_LIST,
  resolveScopeStrategy,
  resolveActionStrategy,
  filterBlocksByScope,
} from "./strategies";

const ALIGN_LABEL_MAP = {
  LEFT: "Căn trái",
  CENTER: "Căn giữa",
  RIGHT: "Căn phải",
  JUSTIFY: "Căn đều",
};

const formatStyleSummary = (style, overwrite = true) => {
  const parts = [];
  if (style.font_name) parts.push(`Font: ${style.font_name}`);
  if (style.font_size_pt) parts.push(`Cỡ: ${style.font_size_pt}pt`);
  if (style.bold) parts.push("Đậm");
  if (style.italic) parts.push("Nghiêng");
  if (style.underline) parts.push("Gạch chân");
  if (style.line_spacing) parts.push(`Giãn dòng: ${style.line_spacing}`);
  if (style.alignment) parts.push(ALIGN_LABEL_MAP[style.alignment] || style.alignment);
  if (style.space_before_pt !== undefined || style.space_after_pt !== undefined) {
    parts.push(`Trước: ${style.space_before_pt ?? "—"}pt / Sau: ${style.space_after_pt ?? "—"}pt`);
  }
  if (parts.length > 0) return parts.join(" • ");
  return overwrite
    ? "Áp dụng theo mặc định (đưa các thuộc tính về mặc định)"
    : "Chưa chọn thuộc tính — chỉnh bên dưới để áp dụng đồng loạt";
};

const SPACING_PRESETS = [
  { label: "Chuẩn NĐ 30/2020 (1.15 · 2/2pt)", value: { line_spacing: 1.15, space_before_pt: 2, space_after_pt: 2 } },
  { label: "Khít / Bảng (1.0 · 0/0pt)", value: { line_spacing: 1.0, space_before_pt: 0, space_after_pt: 0 } },
  { label: "Thoáng (1.5 · 4/4pt)", value: { line_spacing: 1.5, space_before_pt: 4, space_after_pt: 4 } },
];

const TYPOGRAPHY_KEYS = ["font_name", "font_size_pt", "bold", "italic", "underline", "color"];
const PARAGRAPH_KEYS = ["alignment", "line_spacing", "space_before_pt", "space_after_pt"];
const SPACING_KEYS = ["line_spacing", "space_before_pt", "space_after_pt"];
const BOOLEAN_STYLE_KEYS = new Set(["bold", "italic", "underline", "keep_with_next"]);

const resolveRestoredConfig = (entry) => {
  if (!entry || typeof entry !== "object") return null;
  if (entry.titleStyle !== undefined || entry.contentStyle !== undefined) {
    return entry;
  }
  const pseudoBlocks = Object.values(entry).map((sc) => ({ style_config: sc || {} }));
  const common = extractCommonStyleFromBlocks(pseudoBlocks);
  return {
    scope: "all",
    scopeValue: null,
    actionMode: "custom",
    applyTitle: true,
    applyContent: true,
    overwrite: true,
    ...common,
  };
};

const extractCommonKeys = (styleList, keys) => {
  if (!Array.isArray(styleList) || styleList.length === 0) return {};
  const result = {};
  keys.forEach((key) => {
    const firstVal = styleList[0]?.[key];
    if (firstVal === undefined || firstVal === null || firstVal === "") return;
    const allMatch = styleList.every((s) => s?.[key] === firstVal);
    if (allMatch) {
      result[key] = firstVal;
    }
  });
  return result;
};

const extractCommonStyleFromBlocks = (scopedBlocks = []) => {
  if (scopedBlocks.length === 0) {
    return { titleStyle: {}, contentStyle: {}, paragraphStyle: {}, spacingStyle: {} };
  }
  const titleStyles = scopedBlocks.map((b) => b.style_config?.title_style || {});
  const contentStyles = scopedBlocks.map((b) => b.style_config?.content_style || {});
  const paragraphStyle = extractCommonKeys(contentStyles, PARAGRAPH_KEYS);
  const spacingStyle = extractCommonKeys(contentStyles, SPACING_KEYS);
  return {
    titleStyle: extractCommonKeys(titleStyles, TYPOGRAPHY_KEYS),
    contentStyle: extractCommonKeys(contentStyles, TYPOGRAPHY_KEYS),
    paragraphStyle,
    spacingStyle,
  };
};

const updateStyleKey = (prev, key, val) => {
  const next = { ...prev };
  if (val === undefined || val === null || val === "") {
    delete next[key];
    return next;
  }
  if (val === false && !BOOLEAN_STYLE_KEYS.has(key)) {
    delete next[key];
    return next;
  }
  next[key] = val;
  return next;
};

const countActiveStyleProps = (style = {}) =>
  Object.entries(style).filter(
    ([, val]) => val !== undefined && val !== null && val !== "" && val !== false,
  ).length;

const validateBulkInputs = ({
  templateId,
  scope,
  scopeValue,
  actionMode,
  applyTitle,
  applyContent,
  titleStyle,
  contentStyle,
  spacingStyle,
  overwrite,
}) => {
  if (!templateId) return false;
  const scopeErr = resolveScopeStrategy(scope).validate(scopeValue);
  if (scopeErr) {
    message.warning(scopeErr);
    return false;
  }
  if (!applyTitle && !applyContent) {
    message.warning("Vui lòng chọn ít nhất Tiêu đề hoặc Nội dung.");
    return false;
  }
  const actionErr = resolveActionStrategy(actionMode).validate({
    applyTitle,
    applyContent,
    titleStyle,
    contentStyle,
    spacingStyle,
    overwrite,
  });
  if (actionErr) {
    message.warning(actionErr);
    return false;
  }
  return true;
};

const ScopeSelector = ({ scope, scopeValue, onScopeChange, onValueChange, mainSectionOptions, blockOptions }) => {
  const scopeStrategy = resolveScopeStrategy(scope);
  return (
    <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] px-4 py-3 mb-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="text-[13px] font-semibold text-[#1f2937] shrink-0">
          1. Phạm vi áp dụng:
        </span>
        <Radio.Group value={scope} onChange={onScopeChange} className="flex flex-wrap gap-y-1">
          {BULK_SCOPE_LIST.map((item) => (
            <Radio key={item.value} value={item.value}>
              {item.label}
            </Radio>
          ))}
        </Radio.Group>
      </div>
      {scopeStrategy.renderPicker({
        scopeValue,
        onValueChange,
        mainSectionOptions,
        blockOptions,
      })}
    </div>
  );
};

const StyleColumnCard = ({ title, checked, onCheck, style, baseStyle, onChange, onReset, overwrite }) => {
  const count = countActiveStyleProps(style);
  return (
    <div
      className={`border rounded-[10px] bg-white overflow-hidden flex flex-col transition-colors ${
        checked ? "border-[#e2e8f0]" : "border-[#e2e8f0] opacity-70"
      }`}
    >
      <div className="px-4 py-3 border-b border-[#e2e8f0] flex flex-col gap-1">
        <div className="flex items-center justify-between gap-2">
          <label className="flex items-center gap-2 cursor-pointer select-none min-w-0">
            <Checkbox checked={checked} onChange={(e) => onCheck(e.target.checked)} />
            <span className="font-bold text-[14px] text-[#1890ff] truncate">
              {title}
            </span>
            {count > 0 && (
              <Tag color="blue" className="m-0 text-[11px] rounded-[6px]">
                {count}
              </Tag>
            )}
          </label>
          {count > 0 && (
            <Button
              type="link"
              size="small"
              className="px-1 h-auto text-[12px]"
              icon={<UndoOutlined />}
              onClick={onReset}
            >
              Đặt lại
            </Button>
          )}
        </div>
        <div className="text-[12px] text-[#6b7280] pl-6 truncate">
          {formatStyleSummary(style, overwrite)}
        </div>
      </div>
      <div className={`p-4 ${checked ? "" : "opacity-50 pointer-events-none"}`}>
        <StyleControls
          style={style}
          defaultStyle={baseStyle}
          onUpdate={onChange}
          showAlignment={false}
          showSpacing={false}
        />
      </div>
    </div>
  );
};

const QuickSpacingSection = ({
  spacingStyle,
  baseParagraphStyle,
  onChangeSpacing,
  onApplyPreset,
  onResetSpacing,
  applyTitle,
  setApplyTitle,
  applyContent,
  setApplyContent,
  overwrite,
  setOverwrite,
}) => (
  <div className="border border-[#e2e8f0] bg-white rounded-[10px] p-4 flex flex-col gap-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <span className="text-[14px] font-bold text-[#1890ff]">
        Giãn cách toàn văn bản
      </span>
      {Object.keys(spacingStyle).length > 0 && (
        <Button type="link" size="small" className="px-1 h-auto text-[12px]" icon={<UndoOutlined />} onClick={onResetSpacing}>
          Xóa giá trị
        </Button>
      )}
    </div>
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-[12px] text-[#6b7280] mr-1">Mẫu nhanh:</span>
      {SPACING_PRESETS.map((preset) => (
        <Button
          key={preset.label}
          size="small"
          className="text-[12px] rounded-[6px] h-7"
          onClick={() => onApplyPreset(preset.value)}
        >
          {preset.label}
        </Button>
      ))}
    </div>
    <SpacingControls
      style={spacingStyle}
      defaultStyle={baseParagraphStyle}
      onUpdate={onChangeSpacing}
    />
    <div className="flex flex-wrap items-center gap-4 pt-3 border-t border-[#e2e8f0]">
      <Checkbox checked={applyTitle} onChange={(e) => setApplyTitle(e.target.checked)}>Áp dụng cho Tiêu đề mục con</Checkbox>
      <Checkbox checked={applyContent} onChange={(e) => setApplyContent(e.target.checked)}>Áp dụng cho Nội dung</Checkbox>
      <Checkbox checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)}>Ghi đè định dạng hiện có</Checkbox>
    </div>
  </div>
);

const PreviewAffectedBox = ({ previewData }) => {
  if (!previewData) return null;
  return (
    <div className="mt-4 p-3.5 bg-[#f0f9ff] border border-[#bae6fd] rounded-[10px] max-h-48 overflow-y-auto">
      <div className="font-semibold text-[13px] mb-2 text-[#0369a1]">
        Sẽ áp dụng cho {previewData.updated_count} mục con:
      </div>
      <ul className="text-[12px] space-y-1 m-0 pl-4">
        {(previewData.affected_blocks || []).map((b) => (
          <li key={b.id} className="text-[#374151]">
            <span className="font-mono text-[#6b7280]">[{b.code}]</span>{" "}
            <span className="font-medium">{b.name}</span>{" "}
            <span className="text-[#9ca3af]">({b.block_type})</span>
          </li>
        ))}
      </ul>
    </div>
  );
};

export const BulkSpacingModal = ({
  open,
  templateId,
  mainSections = [],
  blocks = [],
  blockLayout = null,
  restoredConfig = null,
  onApplied,
  onClose,
}) => {
  const [actionMode, setActionMode] = useState("custom");
  const [scope, setScope] = useState("all");
  const [scopeValue, setScopeValue] = useState(null);
  const [applyTitle, setApplyTitle] = useState(true);
  const [applyContent, setApplyContent] = useState(true);
  const [titleStyle, setTitleStyle] = useState({});
  const [contentStyle, setContentStyle] = useState({});
  const [paragraphStyle, setParagraphStyle] = useState({});
  const [spacingStyle, setSpacingStyle] = useState({});
  const [tableOptions, setTableOptions] = useState({
    prevent_row_split: true,
    repeat_table_header: true,
  });
  const [overwrite, setOverwrite] = useState(true);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [applyLoading, setApplyLoading] = useState(false);
  const [fetchingBlocks, setFetchingBlocks] = useState(false);
  const [freshBlocks, setFreshBlocks] = useState(null);
  const [freshBlockLayout, setFreshBlockLayout] = useState(null);
  const [previewData, setPreviewData] = useState(null);

  useEffect(() => {
    if (!open || !templateId) {
      setFreshBlocks(null);
      setFreshBlockLayout(null);
      return undefined;
    }
    let cancelled = false;
    setFetchingBlocks(true);
    Promise.allSettled([
      BlockService.getBlocks(templateId),
      TemplateStyleService.getStyleConfig(templateId),
    ])
      .then(([blocksRes, styleRes]) => {
        if (cancelled) return;
        if (blocksRes.status === "fulfilled") {
          const data = blocksRes.value;
          const list = Array.isArray(data) ? data : data?.results || [];
          setFreshBlocks(list);
        } else {
          setFreshBlocks(null);
        }
        if (styleRes.status === "fulfilled" && styleRes.value?.block_layout) {
          setFreshBlockLayout(styleRes.value.block_layout);
        } else {
          setFreshBlockLayout(null);
        }
      })
      .finally(() => {
        if (!cancelled) setFetchingBlocks(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, templateId]);

  const effectiveBlocks = freshBlocks ?? blocks;
  const effectiveBlockLayout = freshBlockLayout ?? blockLayout;
  const namedStyles = effectiveBlockLayout?.named_styles || {};
  const dbTitleBaseStyle = namedStyles.SYLLABUS_HEADING_2 || {
    font_name: "Times New Roman",
    font_size_pt: 13,
    alignment: "LEFT",
    bold: true,
  };
  const dbContentBaseStyle = namedStyles.SYLLABUS_BODY || {
    font_name: "Times New Roman",
    font_size_pt: 13,
    alignment: "JUSTIFY",
    bold: false,
    line_spacing: 1.15,
    space_before_pt: 0,
    space_after_pt: 6,
  };

  const scopedBlocks = useMemo(
    () => filterBlocksByScope(effectiveBlocks, mainSections, scope, scopeValue),
    [effectiveBlocks, mainSections, scope, scopeValue],
  );

  useEffect(() => {
    setPreviewData(null);
    if (!open || !restoredConfig) return;
    const restored = resolveRestoredConfig(restoredConfig);
    if (!restored) return;
    setActionMode(restored.actionMode || "custom");
    setScope(restored.scope || "all");
    setScopeValue(restored.scopeValue ?? null);
    setApplyTitle(restored.applyTitle ?? true);
    setApplyContent(restored.applyContent ?? true);
    setOverwrite(restored.overwrite ?? true);
    setTitleStyle(restored.titleStyle || {});
    setContentStyle(restored.contentStyle || {});
    setParagraphStyle(restored.paragraphStyle || {});
    setSpacingStyle(restored.spacingStyle || {});
  }, [open, restoredConfig]);

  useEffect(() => {
    setPreviewData(null);
    if (!open || restoredConfig) return;
    const common = extractCommonStyleFromBlocks(scopedBlocks);
    setTitleStyle(common.titleStyle);
    setContentStyle(common.contentStyle);
    setParagraphStyle(common.paragraphStyle);
    setSpacingStyle(common.spacingStyle);
  }, [open, restoredConfig, scopedBlocks]);

  const handleResetForm = () => {
    setTitleStyle({});
    setContentStyle({});
    setParagraphStyle({});
    setSpacingStyle({});
    setPreviewData(null);
  };

  useEffect(() => {
    setPreviewData(null);
  }, [actionMode, scope, scopeValue, applyTitle, applyContent, titleStyle, contentStyle, paragraphStyle, spacingStyle, overwrite]);

  const blockOptions = useMemo(
    () => (effectiveBlocks || []).map((b) => ({ value: b.id, label: `${b.name || b.code} (${b.block_type || "text"})` })),
    [effectiveBlocks],
  );
  const mainSectionOptions = useMemo(
    () => (mainSections || []).map((ms) => ({ value: ms.id, label: `${ms.position}. ${ms.name || ms.code}` })),
    [mainSections],
  );

  const handleScopeChange = (e) => {
    const nextScope = e.target.value;
    setScope(nextScope);
    setScopeValue(resolveScopeStrategy(nextScope).defaultValue);
    setPreviewData(null);
  };

  const activeActionStrategy = resolveActionStrategy(actionMode);

  const buildPayload = (dryRun) =>
    activeActionStrategy.buildPayload(
      {
        scope,
        scopeValue,
        applyTitle,
        applyContent,
        titleStyle,
        contentStyle,
        paragraphStyle,
        spacingStyle,
        tableOptions,
        overwrite,
      },
      dryRun,
    );

  const handleDryRun = async () => {
    if (
      !validateBulkInputs({
        templateId,
        scope,
        scopeValue,
        actionMode,
        applyTitle,
        applyContent,
        titleStyle: { ...titleStyle, ...paragraphStyle },
        contentStyle: { ...contentStyle, ...paragraphStyle },
        spacingStyle,
        overwrite,
      })
    )
      return;
    try {
      setPreviewLoading(true);
      const res = await BlockService.bulkSpacing(templateId, buildPayload(true));
      setPreviewData(res);
      if (res?.updated_count === 0) message.info("Không có mục con nào khớp với phạm vi đã chọn.");
    } catch (err) {
      message.error(getApiErrorMessage(err, "Không thể xem trước."));
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleApply = async () => {
    if (
      !validateBulkInputs({
        templateId,
        scope,
        scopeValue,
        actionMode,
        applyTitle,
        applyContent,
        titleStyle: { ...titleStyle, ...paragraphStyle },
        contentStyle: { ...contentStyle, ...paragraphStyle },
        spacingStyle,
        overwrite,
      })
    )
      return;
    try {
      setApplyLoading(true);
      const beforeCommon = extractCommonStyleFromBlocks(scopedBlocks);
      const undoEntry = {
        scope,
        scopeValue,
        actionMode,
        applyTitle,
        applyContent,
        overwrite,
        titleStyle: beforeCommon.titleStyle,
        contentStyle: beforeCommon.contentStyle,
        paragraphStyle: beforeCommon.paragraphStyle,
        spacingStyle: beforeCommon.spacingStyle,
      };
      const res = await BlockService.bulkSpacing(templateId, buildPayload(false));
      message.success(activeActionStrategy.formatSuccess(res?.updated_count ?? 0));
      if (onApplied) onApplied(res, undoEntry);
      onClose();
    } catch (err) {
      message.error(getApiErrorMessage(err, "Áp dụng định dạng thất bại."));
    } finally {
      setApplyLoading(false);
    }
  };

  return (
    <Modal
      title={
        <span className="text-[18px] font-bold text-[#1f2937]">
          Định dạng đồng loạt toàn mẫu
        </span>
      }
      open={open}
      onCancel={onClose}
      width={940}
      styles={{ body: { maxHeight: "76vh", overflowY: "auto", paddingTop: 12 } }}
      footer={
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
          <Button
            icon={<UndoOutlined />}
            onClick={handleResetForm}
            className="h-9 px-3.5 rounded-[8px] font-medium text-[#6b7280]"
          >
            Xóa lựa chọn
          </Button>
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={onClose} className="h-9 px-4 rounded-[8px] font-medium">
              Đóng
            </Button>
            <Button
              onClick={handleDryRun}
              loading={previewLoading}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Xem trước các mục sẽ áp dụng
            </Button>
            <Button
              type="primary"
              danger={activeActionStrategy.isDanger}
              onClick={handleApply}
              loading={applyLoading}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              {activeActionStrategy.submitLabel}
            </Button>
          </div>
        </div>
      }
    >
      <Spin spinning={fetchingBlocks}>
      {restoredConfig && (
        <Alert
          type="info"
          showIcon
          className="mb-3 rounded-[8px]"
          title="Đã khôi phục thiết lập trước đó (chưa áp dụng). Bấm «Áp dụng đồng loạt» nếu muốn lưu."
        />
      )}
      <Form layout="vertical">
        <ScopeSelector
          scope={scope}
          scopeValue={scopeValue}
          onScopeChange={handleScopeChange}
          onValueChange={setScopeValue}
          mainSectionOptions={mainSectionOptions}
          blockOptions={blockOptions}
        />

        <div className="flex flex-wrap items-center gap-2 mb-4">
          {BULK_ACTION_LIST.map((tab) => {
            const isSelected = actionMode === tab.value;
            return (
              <button
                key={tab.value}
                type="button"
                onClick={() => setActionMode(tab.value)}
                className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
                  isSelected
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {actionMode === "spacing" && (
          <QuickSpacingSection
            spacingStyle={spacingStyle}
            baseParagraphStyle={dbContentBaseStyle}
            onChangeSpacing={(k, v) => setSpacingStyle((prev) => updateStyleKey(prev, k, v))}
            onApplyPreset={(preset) => setSpacingStyle({ ...preset })}
            onResetSpacing={() => setSpacingStyle({})}
            applyTitle={applyTitle}
            setApplyTitle={setApplyTitle}
            applyContent={applyContent}
            setApplyContent={setApplyContent}
            overwrite={overwrite}
            setOverwrite={setOverwrite}
          />
        )}

        {actionMode === "reset" && (
          <div className="flex flex-col gap-3 border border-[#fecaca] bg-[#fef2f2]/40 rounded-[10px] p-4">
            <Alert
              type="info"
              showIcon
              title="Xóa các định dạng riêng của từng mục con để trở về phông chữ và bố cục chung của mẫu (có thể hoàn tác)."
            />
            <div className="flex flex-wrap items-center gap-6">
              <Checkbox checked={applyTitle} onChange={(e) => setApplyTitle(e.target.checked)}>
                Khôi phục Tiêu đề mục con về mặc định
              </Checkbox>
              <Checkbox checked={applyContent} onChange={(e) => setApplyContent(e.target.checked)}>
                Khôi phục Nội dung về mặc định
              </Checkbox>
            </div>
          </div>
        )}

        {actionMode === "custom" && (
          <div className="flex flex-col gap-3">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <StyleColumnCard
                title="Tiêu đề mục con"
                checked={applyTitle}
                onCheck={setApplyTitle}
                style={titleStyle}
                baseStyle={dbTitleBaseStyle}
                overwrite={overwrite}
                onChange={(key, val) => setTitleStyle((prev) => updateStyleKey(prev, key, val))}
                onReset={() => setTitleStyle({})}
              />
              <StyleColumnCard
                title="Nội dung trình bày"
                checked={applyContent}
                onCheck={setApplyContent}
                style={contentStyle}
                baseStyle={dbContentBaseStyle}
                overwrite={overwrite}
                onChange={(key, val) => setContentStyle((prev) => updateStyleKey(prev, key, val))}
                onReset={() => setContentStyle({})}
              />
            </div>

            <div className="border border-[#e2e8f0] rounded-[10px] bg-white overflow-hidden">
              <div className="px-4 py-2.5 border-b border-[#e2e8f0] flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[13px] text-[#1890ff]">
                    Căn lề &amp; Giãn cách đoạn (dùng chung)
                  </span>
                  {Object.keys(paragraphStyle).length > 0 && (
                    <Tag color="blue" className="m-0 text-[11px] rounded-[6px]">
                      {Object.keys(paragraphStyle).length}
                    </Tag>
                  )}
                </div>
                {Object.keys(paragraphStyle).length > 0 && (
                  <Button
                    type="link"
                    size="small"
                    className="px-1 h-auto text-[12px]"
                    icon={<UndoOutlined />}
                    onClick={() => setParagraphStyle({})}
                  >
                    Đặt lại
                  </Button>
                )}
              </div>
              <div className="p-4">
                <ParagraphLayoutControls
                  style={paragraphStyle}
                  defaultStyle={dbContentBaseStyle}
                  onUpdate={(key, val) => setParagraphStyle((prev) => updateStyleKey(prev, key, val))}
                  showKeepWithNext
                />
                <div className="mt-3 pt-3 border-t border-[#e2e8f0]">
                  <TablePaginationControls
                    layout="grid"
                    preventRowSplit={tableOptions.prevent_row_split}
                    repeatTableHeader={tableOptions.repeat_table_header}
                    onChangePreventRowSplit={(checked) =>
                      setTableOptions((prev) => ({ ...prev, prevent_row_split: checked }))
                    }
                    onChangeRepeatTableHeader={(checked) =>
                      setTableOptions((prev) => ({ ...prev, repeat_table_header: checked }))
                    }
                  />
                </div>
              </div>
            </div>
            <Checkbox checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)}>
              Ghi đè toàn bộ định dạng hiện tại theo thiết lập trong hộp thoại này (kể cả giá trị mặc định)
            </Checkbox>
          </div>
        )}
      </Form>
      <PreviewAffectedBox previewData={previewData} />
      </Spin>
    </Modal>
  );
};

export default BulkSpacingModal;
