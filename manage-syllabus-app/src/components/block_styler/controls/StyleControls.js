import React from "react";
import { Select, InputNumber, Button, ColorPicker, Switch } from "antd";
import {
  BoldOutlined,
  ItalicOutlined,
  UnderlineOutlined,
} from "@ant-design/icons";
import {
  FONT_OPTIONS,
  ALIGN_OPTIONS,
  ADMINISTRATIVE_COLORS,
} from "../config/blockStyleConstants";

const extractHexColor = (color) => {
  if (!color) return null;
  if (typeof color === "string") return color.toUpperCase();
  if (typeof color.toHexString === "function") return color.toHexString().toUpperCase();
  return String(color).toUpperCase();
};

const BASE_LINE_SPACING_OPTIONS = [
  { label: "1.0", value: 1.0 },
  { label: "1.15", value: 1.15 },
  { label: "1.5", value: 1.5 },
  { label: "2.0", value: 2.0 },
];

const buildLineSpacingOptions = (activeVal, defaultVal) => {
  const options = [...BASE_LINE_SPACING_OPTIONS];
  const extras = [defaultVal, activeVal]
    .map((v) => Number(v))
    .filter((v) => Number.isFinite(v) && v > 0);

  extras.forEach((num) => {
    if (options.some((opt) => Math.abs(opt.value - num) < 0.001)) return;
    const isTemplateDefault =
      Number.isFinite(Number(defaultVal)) && Math.abs(Number(defaultVal) - num) < 0.001;
    options.push({
      label: isTemplateDefault ? `${num} (Mặc định)` : String(num),
      value: num,
    });
  });

  return options.sort((a, b) => a.value - b.value);
};

export const SpacingControls = ({
  style = {},
  defaultStyle = {},
  onUpdate,
  neutralEmpty = false,
}) => {
  const effectiveLineSpacing = neutralEmpty
    ? (style.line_spacing ?? undefined)
    : (style.line_spacing || defaultStyle.line_spacing || 1.15);
  const lineSpacingOptions = buildLineSpacingOptions(
    effectiveLineSpacing,
    defaultStyle.line_spacing,
  );

  return (
  <div className="space-y-2 pt-2 border-t border-gray-200 mt-2">
    <div className="text-xs font-semibold text-gray-700">Khoảng cách:</div>
    <div className="grid grid-cols-3 gap-2">
      <div>
        <div className="flex items-baseline justify-between mb-1">
          <label className="text-[11px] text-gray-600 leading-tight">Giãn dòng:</label>
          {!style.line_spacing && (
            <span className="text-[9px] text-gray-400 italic leading-tight">(Mặc định)</span>
          )}
        </div>
        <Select
          className="w-full text-xs"
          style={{ opacity: style.line_spacing ? 1 : 0.65 }}
          allowClear={neutralEmpty}
          placeholder={neutralEmpty ? "Mặc định" : undefined}
          value={effectiveLineSpacing}
          options={lineSpacingOptions}
          onChange={(val) => onUpdate("line_spacing", val)}
        />
      </div>
      <div>
        <div className="flex items-baseline justify-between mb-1">
          <label className="text-[11px] text-gray-600 leading-tight">Trước (pt):</label>
          {style.space_before_pt === undefined && (
            <span className="text-[9px] text-gray-400 italic leading-tight">(Mặc định)</span>
          )}
        </div>
        <InputNumber
          className="w-full text-xs"
          style={{ opacity: style.space_before_pt !== undefined ? 1 : 0.65 }}
          min={0}
          max={72}
          placeholder={neutralEmpty ? "Mặc định" : undefined}
          value={
            style.space_before_pt !== undefined
              ? style.space_before_pt
              : neutralEmpty
                ? null
                : (defaultStyle.space_before_pt || 0)
          }
          onChange={(val) => onUpdate("space_before_pt", neutralEmpty ? val : (val ?? 0))}
        />
      </div>
      <div>
        <div className="flex items-baseline justify-between mb-1">
          <label className="text-[11px] text-gray-600 leading-tight">Sau (pt):</label>
          {style.space_after_pt === undefined && (
            <span className="text-[9px] text-gray-400 italic leading-tight">(Mặc định)</span>
          )}
        </div>
        <InputNumber
          className="w-full text-xs"
          style={{ opacity: style.space_after_pt !== undefined ? 1 : 0.65 }}
          min={0}
          max={72}
          placeholder={neutralEmpty ? "Mặc định" : undefined}
          value={
            style.space_after_pt !== undefined
              ? style.space_after_pt
              : neutralEmpty
                ? null
                : (defaultStyle.space_after_pt || 6)
          }
          onChange={(val) => onUpdate("space_after_pt", neutralEmpty ? val : (val ?? 0))}
        />
      </div>
    </div>
  </div>
  );
};

export const ParagraphLayoutControls = ({
  style = {},
  defaultStyle = {},
  onUpdate,
  neutralEmpty = false,
  showKeepWithNext = false,
}) => (
  <div className="space-y-3">
    <div>
      <div className="flex items-baseline justify-between mb-1">
        <label className="text-xs text-gray-600 leading-tight">Căn lề đoạn văn:</label>
        {!style.alignment && (
          <span className="text-[10px] text-gray-400 italic leading-tight">(Mặc định)</span>
        )}
      </div>
      <Select
        className="w-full"
        style={{ opacity: style.alignment ? 1 : 0.65 }}
        allowClear={neutralEmpty}
        placeholder={neutralEmpty ? "Mặc định (giữ nguyên)" : undefined}
        value={
          neutralEmpty
            ? (style.alignment ? style.alignment.toUpperCase() : undefined)
            : (style.alignment || defaultStyle.alignment || "LEFT").toUpperCase()
        }
        options={ALIGN_OPTIONS}
        onChange={(val) => onUpdate("alignment", val)}
      />
    </div>
    <SpacingControls
      style={style}
      defaultStyle={defaultStyle}
      onUpdate={onUpdate}
      neutralEmpty={neutralEmpty}
    />
    {showKeepWithNext && (
      <div className="pt-2 border-t border-gray-200 flex items-start justify-between gap-2">
        <div className="flex flex-col">
          <span className="text-xs text-gray-700 font-medium">
            Giữ tiêu đề đi liền với nội dung bên dưới
          </span>
          <span className="text-[11px] text-gray-400">
            Tránh rớt tiêu đề đứng lẻ ở cuối trang khi xuất bản Word
          </span>
        </div>
        <Switch
          size="small"
          checked={style.keep_with_next !== false}
          onChange={(checked) => onUpdate("keep_with_next", checked)}
        />
      </div>
    )}
  </div>
);

export const StyleControls = ({
  style = {},
  defaultStyle = {},
  onUpdate,
  showSpacing = false,
  showAlignment = true,
  neutralEmpty = false,
}) => {
  const isBold = neutralEmpty
    ? Boolean(style.bold)
    : (style.bold !== undefined ? style.bold : defaultStyle.bold);
  const isItalic = neutralEmpty
    ? Boolean(style.italic)
    : (style.italic !== undefined ? style.italic : defaultStyle.italic);
  const isUnderline = neutralEmpty
    ? Boolean(style.underline)
    : (style.underline !== undefined ? style.underline : defaultStyle.underline);

  const toggleFlag = (field, currentVal) => {
    if (!neutralEmpty) {
      onUpdate(field, !currentVal);
      return;
    }
    onUpdate(field, style[field] ? undefined : true);
  };

  return (
    <div className="space-y-3">
      <div>
        <div className="flex items-baseline justify-between mb-1">
          <label className="text-xs text-gray-600 leading-tight">Phông chữ:</label>
          {!style.font_name && (
            <span className="text-[10px] text-gray-400 italic leading-tight">(Mặc định)</span>
          )}
        </div>
        <Select
          className="w-full"
          style={{ opacity: style.font_name ? 1 : 0.65 }}
          allowClear={neutralEmpty}
          placeholder={neutralEmpty ? "Mặc định (giữ nguyên)" : undefined}
          value={
            neutralEmpty
              ? (style.font_name || undefined)
              : (style.font_name || defaultStyle.font_name || "Times New Roman")
          }
          options={FONT_OPTIONS}
          onChange={(val) => onUpdate("font_name", val)}
        />
      </div>

      <div className="flex items-start gap-3">
        <div className="flex-1">
          <div className="flex items-baseline justify-between mb-1">
            <label className="text-xs text-gray-600 leading-tight">Cỡ chữ (pt):</label>
            {!style.font_size_pt && (
              <span className="text-[10px] text-gray-400 italic leading-tight">(Mặc định)</span>
            )}
          </div>
          <InputNumber
            className="w-full"
            style={{ opacity: style.font_size_pt ? 1 : 0.65 }}
            min={8}
            max={36}
            placeholder={neutralEmpty ? "Mặc định" : undefined}
            value={
              neutralEmpty
                ? (style.font_size_pt ?? null)
                : (style.font_size_pt || defaultStyle.font_size_pt || 13)
            }
            onChange={(val) => onUpdate("font_size_pt", val)}
          />
        </div>
        {showAlignment && (
          <div className="flex-1">
            <div className="flex items-baseline justify-between mb-1">
              <label className="text-xs text-gray-600 leading-tight">Căn lề:</label>
              {!style.alignment && (
                <span className="text-[10px] text-gray-400 italic leading-tight">(Mặc định)</span>
              )}
            </div>
            <Select
              className="w-full"
              style={{ opacity: style.alignment ? 1 : 0.65 }}
              allowClear={neutralEmpty}
              placeholder={neutralEmpty ? "Mặc định (giữ nguyên)" : undefined}
              value={
                neutralEmpty
                  ? (style.alignment ? style.alignment.toUpperCase() : undefined)
                  : (style.alignment || defaultStyle.alignment || "LEFT").toUpperCase()
              }
              options={ALIGN_OPTIONS}
              onChange={(val) => onUpdate("alignment", val)}
            />
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 pt-1 flex-wrap">
        <Button
          type={isBold ? "primary" : "default"}
          icon={<BoldOutlined />}
          size="small"
          onClick={() => toggleFlag("bold", isBold)}
        >
          Đậm
        </Button>
        <Button
          type={isItalic ? "primary" : "default"}
          icon={<ItalicOutlined />}
          size="small"
          onClick={() => toggleFlag("italic", isItalic)}
        >
          Nghiêng
        </Button>
        <Button
          type={isUnderline ? "primary" : "default"}
          icon={<UnderlineOutlined />}
          size="small"
          onClick={() => toggleFlag("underline", isUnderline)}
        >
          Gạch chân
        </Button>
        <div className="flex items-center gap-1.5 ml-auto">
          <span className="text-xs text-gray-500">Màu chữ:</span>
          <ColorPicker
            value={
              neutralEmpty
                ? (style.color || undefined)
                : (style.color || defaultStyle.color || "#000000")
            }
            presets={ADMINISTRATIVE_COLORS}
            format="hex"
            allowClear
            onClear={() => onUpdate("color", neutralEmpty ? undefined : null)}
            onChange={(color) => onUpdate("color", extractHexColor(color))}
            size="small"
            showText={false}
          />
        </div>
      </div>

      {showSpacing && (
        <SpacingControls
          style={style}
          defaultStyle={defaultStyle}
          onUpdate={onUpdate}
          neutralEmpty={neutralEmpty}
        />
      )}
    </div>
  );
};

export default StyleControls;
