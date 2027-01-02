import React from "react";

const getMatrixCellWidth = (ci) => (ci === 0 ? "54px" : "56px");

export const parseCheckboxText = (rawText) => {
  const text = (rawText || "").trim();
  if (!text) return null;
  const checkedMatch = text.match(/^(X|x|☑|☒|✓|✔)\s+(.+)$/);
  if (checkedMatch) {
    return { checked: true, symbol: checkedMatch[1], label: checkedMatch[2].trim() };
  }
  const uncheckedMatch = text.match(/^(☐|□)\s+(.+)$/);
  if (uncheckedMatch) {
    return { checked: false, symbol: uncheckedMatch[1], label: uncheckedMatch[2].trim() };
  }
  return null;
};

export const resolveCheckboxTextStyle = (cell = {}) => {
  const firstPara = cell.paragraphs?.[0] || {};
  const runs = firstPara.runs || [];
  const labelRun = runs.length > 1 ? runs[runs.length - 1] : (runs[0] || {});
  const bold = labelRun.bold ?? cell.bold ?? false;
  const italic = labelRun.italic ?? cell.italic ?? false;
  const underline = labelRun.underline ?? cell.underline ?? false;
  const color = labelRun.color || cell.color || "#000000";
  const fontName = labelRun.font_name || cell.font_name || "'Times New Roman', Times, serif";
  const fontSizePt = labelRun.font_size_pt || cell.font_size_pt || 12;
  const lineSpacing = firstPara.line_spacing || cell.line_spacing || 1.15;
  const spaceBeforePt = firstPara.space_before_pt ?? cell.space_before_pt ?? 0;
  const spaceAfterPt = firstPara.space_after_pt ?? cell.space_after_pt ?? 0;
  const alignment = (firstPara.alignment || cell.alignment || "LEFT").toLowerCase();
  return {
    color,
    fontFamily: fontName,
    fontSize: `${fontSizePt}pt`,
    fontWeight: bold ? "bold" : "normal",
    fontStyle: italic ? "italic" : "normal",
    textDecoration: underline ? "underline" : "none",
    lineHeight: lineSpacing,
    marginTop: `${spaceBeforePt}pt`,
    marginBottom: `${spaceAfterPt}pt`,
    textAlign: alignment === "justify" ? "justify" : alignment,
  };
};

export const renderCheckbox = (checked, label, textStyle = {}, symbol = null) => {
  const color = textStyle.color || "#000000";
  const displaySymbol = symbol || (checked ? "x" : "☐");
  const isBoxGlyph =
    displaySymbol === "☐" ||
    displaySymbol === "□" ||
    displaySymbol === "☑" ||
    displaySymbol === "☒";
  const symbolFont = isBoxGlyph
    ? "'DejaVu Sans', 'Segoe UI Symbol', sans-serif"
    : textStyle.fontFamily || "'Times New Roman', Times, serif";

  return (
    <div
      className="flex items-baseline gap-2"
      style={{
        lineHeight: textStyle.lineHeight ?? 1.15,
        marginTop: textStyle.marginTop,
        marginBottom: textStyle.marginBottom,
        color,
      }}
    >
      <span
        className="w-5 shrink-0 inline-flex items-center justify-center leading-none select-none"
        style={{
          fontFamily: symbolFont,
          fontSize: textStyle.fontSize || "12pt",
          fontWeight: "normal",
          fontStyle: "normal",
          textDecoration: "none",
          color,
        }}
        aria-label={checked ? "Đã chọn" : "Chưa chọn"}
      >
        {displaySymbol}
      </span>
      <span
        className="flex-1"
        style={{
          fontFamily: textStyle.fontFamily || "'Times New Roman', Times, serif",
          fontSize: textStyle.fontSize || "12pt",
          fontWeight: textStyle.fontWeight || "normal",
          fontStyle: textStyle.fontStyle || "normal",
          textDecoration: textStyle.textDecoration || "none",
          color,
          textAlign: textStyle.textAlign || "left",
        }}
      >
        {label}
      </span>
    </div>
  );
};

export const getCellWidth = (customPercentages, isKeyValue, isMatrix, ci, colspan = 1) => {
  if (isMatrix) return getMatrixCellWidth(ci);
  if (customPercentages) {
    const span = Math.max(1, colspan || 1);
    if (span === 1) return `${customPercentages[ci].toFixed(1)}%`;
    const slice = customPercentages.slice(ci, ci + span);
    const total = slice.reduce((acc, w) => acc + (w || 0), 0);
    return total > 0 ? `${total.toFixed(1)}%` : undefined;
  }
  if (isKeyValue) return ci === 0 ? "35%" : "65%";
  return undefined;
};

export const getCellPadding = (isBorderless, isMatrix, isLegend) => {
  if (isLegend) return "3px 16px";
  if (isBorderless) return "3px 12px 3px 0";
  if (isMatrix) return "4px 4px";
  return "4px 8px";
};

export const getCellMinWidth = (isMatrix, isFixedLayout, ci, isLegend) => {
  if (isLegend) return "160px";
  if (isMatrix) return ci === 0 ? "50px" : "52px";
  if (isFixedLayout) return "55px";
  return "80px";
};

export const getPercentages = (isBorderless, isMatrix, formula, numCols) => {
  if (isBorderless || isMatrix || !formula || typeof formula !== "string") return null;
  const matches = formula.match(/\d+(?:\.\d+)?/g);
  if (!matches || matches.length !== numCols) return null;
  const weights = matches.map((n) => parseFloat(n)).filter((n) => n > 0);
  if (weights.length !== numCols) return null;
  const sum = weights.reduce((acc, w) => acc + w, 0);
  if (sum <= 0) return null;
  return weights.map((w) => (w / sum) * 100);
};

export const getMinTableWidth = (isBorderless, isMatrix, numCols) => {
  if (isBorderless || isMatrix) return "auto";
  if (numCols <= 3) return "100%";
  if (numCols === 4) return "560px";
  if (numCols === 5) return "680px";
  return Math.max(800, numCols * 115);
};

export const getEffectiveAlignment = (isMatrix, currentAlign, cellAlign) => {
  if (isMatrix) return "center";
  if (currentAlign) return currentAlign.toLowerCase();
  return (cellAlign || "left").toLowerCase();
};
