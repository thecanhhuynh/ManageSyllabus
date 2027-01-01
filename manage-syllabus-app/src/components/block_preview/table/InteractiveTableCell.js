import React from "react";
import {Popover, Tag, Tooltip} from "antd";
import {EditOutlined} from "@ant-design/icons";
import ParagraphRenderer from "../ParagraphRenderer";
import {CellAlignPopoverContent, ALIGN_LABELS} from "./CellAlignmentPopover";
import {HeaderCellPopoverContent} from "./HeaderCellPopoverContent";
import {
  getCellWidth,
  getCellMinWidth,
  getCellPadding,
  getEffectiveAlignment,
  parseCheckboxText,
  renderCheckbox,
  resolveCheckboxTextStyle,
} from "./TablePreviewHelpers";

export const TableCellContent = ({ cell, isMatrix, isCheckbox, effectiveAlign, overrideText }) => {
  if (isCheckbox) {
    const parsed = parseCheckboxText(cell.text);
    if (parsed) {
      return renderCheckbox(
        parsed.checked,
        parsed.label,
        resolveCheckboxTextStyle(cell),
        parsed.symbol,
      );
    }
  }
  if (overrideText !== undefined && overrideText !== null) {
    return (
      <p
        style={{
          margin: "0",
          marginTop: `${cell.space_before_pt || 0}pt`,
          marginBottom: `${cell.space_after_pt || 0}pt`,
          lineHeight: cell.line_spacing || 1.15,
          textAlign: effectiveAlign,
          whiteSpace: isMatrix ? "nowrap" : undefined,
          fontWeight: cell.bold ? "bold" : "inherit",
          fontStyle: cell.italic ? "italic" : "normal",
        }}
      >
        {overrideText}
      </p>
    );
  }
  if (cell.paragraphs && cell.paragraphs.length > 0) {
    return cell.paragraphs.map((p, pi) => (
      <ParagraphRenderer
        key={pi}
        para={p}
        alignOverride={isMatrix ? "center" : effectiveAlign}
        whiteSpaceOverride={isMatrix ? "nowrap" : undefined}
        paddingOverride={isMatrix ? 0 : undefined}
      />
    ));
  }
  return (
    <p
      style={{
        margin: "0",
        marginTop: `${cell.space_before_pt || 0}pt`,
        marginBottom: `${cell.space_after_pt || 0}pt`,
        lineHeight: cell.line_spacing || 1.15,
        textAlign: effectiveAlign,
        whiteSpace: isMatrix ? "nowrap" : undefined,
      }}
    >
      {cell.text}
    </p>
  );
};

const getInteractiveCellStyle = (params) => {
  const {
    width,
    minWidth,
    maxWidth,
    isBorderless,
    isCheckbox,
    isMatrix,
    isLegend,
    effectiveAlign,
    cell,
    isSelected,
  } = params;
  return {
    width,
    minWidth,
    maxWidth,
    border: isBorderless ? "none" : "1px solid #000000",
    padding: getCellPadding(isBorderless, isMatrix, isLegend),
    boxSizing: "border-box",
    verticalAlign: isCheckbox ? "top" : "middle",
    wordBreak: isMatrix ? "normal" : "break-word",
    overflowWrap: isMatrix ? "normal" : "anywhere",
    hyphens: isMatrix ? "none" : "auto",
    whiteSpace: isMatrix ? "nowrap" : "normal",
    textAlign: effectiveAlign,
    backgroundColor: isSelected
      ? "rgba(219, 234, 254, 0.65)"
      : cell.bg_color || "transparent",
    fontFamily: cell.font_name || "inherit",
    fontSize: `${cell.font_size_pt || 10}pt`,
    fontWeight: cell.bold ? "bold" : "normal",
    fontStyle: cell.italic ? "italic" : "normal",
    color: cell.color || "inherit",
    lineHeight: 1.25,
    outline: isSelected ? "2px solid #2563eb" : undefined,
    outlineOffset: "-2px",
  };
};

const HeaderCellWrapper = ({
  content,
  popoverOpen,
  colMeta,
  currentAlign,
  ci,
  onUpdateColumnLabel,
  onResetColumnLabel,
  onSelectAlign,
  onClearAlign,
  onClosePopover,
}) => (
  <Popover
    open={popoverOpen}
    trigger="click"
    placement="bottom"
    onOpenChange={(visible) => {
      if (!visible && onClosePopover) {
        onClosePopover();
      }
    }}
    getPopupContainer={(trigger) =>
      trigger.closest(".preview-container") ||
      trigger.closest(".ant-drawer-content-wrapper") ||
      trigger.closest(".ant-drawer-body") ||
      trigger.parentElement ||
      document.body
    }
    content={
      <HeaderCellPopoverContent
        colMeta={colMeta}
        currentAlign={currentAlign}
        onUpdateLabel={onUpdateColumnLabel}
        onResetLabel={onResetColumnLabel}
        onSelectAlign={onSelectAlign}
        onClearAlign={onClearAlign}
      />
    }
  >
    <div className="w-full h-full min-h-[22px] flex items-center relative pointer-events-none">
      <div className="flex-1">{content}</div>
      <span className="absolute -top-1 -right-1 opacity-0 group-hover:opacity-100 transition-opacity text-[9px] text-blue-600 bg-blue-100/90 rounded px-1 shadow-xs flex items-center">
        <EditOutlined />
      </span>
    </div>
  </Popover>
);

const StandardCellWrapper = ({
  content,
  popoverOpen,
  ri,
  ci,
  currentAlign,
  onSelectAlign,
  onClearAlign,
  onClosePopover,
}) => {
  const popoverTitle = (
    <div className="text-[11px] font-semibold text-gray-800 flex items-center justify-between gap-2">
      <span>
        Ô Hàng {ri === 0 ? "Tiêu đề" : ri}, Cột {ci + 1}
      </span>
      {currentAlign && (
        <Tag className="mr-0 text-[10px]">
          Căn {ALIGN_LABELS[currentAlign] || currentAlign}
        </Tag>
      )}
    </div>
  );

  return (
    <Popover
      open={popoverOpen}
      trigger="click"
      placement="top"
      onOpenChange={(visible) => {
        if (!visible && onClosePopover) {
          onClosePopover();
        }
      }}
      getPopupContainer={(trigger) =>
        trigger.closest(".preview-container") ||
        trigger.closest(".ant-drawer-content-wrapper") ||
        trigger.closest(".ant-drawer-body") ||
        trigger.parentElement ||
        document.body
      }
      title={popoverTitle}
      content={
        <CellAlignPopoverContent
          currentAlign={currentAlign}
          onSelectAlign={onSelectAlign}
          onClearAlign={onClearAlign}
        />
      }
    >
      <div className="w-full h-full min-h-[22px] flex items-center pointer-events-none">
        <div className="flex-1">{content}</div>
      </div>
    </Popover>
  );
};

const CellInnerWrapper = ({
  cell,
  isMatrix,
  isCheckbox,
  effectiveAlign,
  currentAlign,
  ri,
  ci,
  popoverOpen,
  interactiveCellAlign,
  onSelectAlign,
  onClearAlign,
  colMeta,
  overrideText,
  onUpdateColumnLabel,
  onResetColumnLabel,
  onClosePopover,
}) => {
  const content = (
    <TableCellContent
      cell={cell}
      isMatrix={isMatrix}
      isCheckbox={isCheckbox}
      effectiveAlign={effectiveAlign}
      overrideText={overrideText}
    />
  );
  if (!interactiveCellAlign) return content;

  const isHeaderCell = (ri === 0 || cell.is_header) && Boolean(colMeta);
  if (isHeaderCell) {
    return (
      <HeaderCellWrapper
        content={content}
        popoverOpen={popoverOpen}
        colMeta={colMeta}
        currentAlign={currentAlign}
        ci={ci}
        onUpdateColumnLabel={onUpdateColumnLabel}
        onResetColumnLabel={onResetColumnLabel}
        onSelectAlign={onSelectAlign}
        onClearAlign={onClearAlign}
        onClosePopover={onClosePopover}
      />
    );
  }

  return (
    <StandardCellWrapper
      content={content}
      popoverOpen={popoverOpen}
      ri={ri}
      ci={ci}
      currentAlign={currentAlign}
      onSelectAlign={onSelectAlign}
      onClearAlign={onClearAlign}
      onClosePopover={onClosePopover}
    />
  );
};

const resolveHeaderColumnMeta = ({
  isHeaderRow,
  isSpanningHeader,
  isBadgeCell,
  columnsMetadata,
  effectiveCi,
  cellText,
}) => {
  if (!isHeaderRow || isSpanningHeader || isBadgeCell) return null;

  const normalizedText = (cellText || "").trim();
  const matched = columnsMetadata
    ? (columnsMetadata.find((c) => c.ci === effectiveCi) ||
       columnsMetadata.find(
         (c) =>
           c.defaultLabel &&
           normalizedText &&
           (normalizedText.toLowerCase().includes(c.defaultLabel.toLowerCase()) ||
            c.defaultLabel.toLowerCase().includes(normalizedText.toLowerCase()))
       ) ||
       columnsMetadata[effectiveCi])
    : null;

  if (matched) {
    const rawDefault = matched.isCustom ? matched.defaultLabel : (normalizedText || matched.defaultLabel);
    return {
      ...matched,
      defaultLabel: rawDefault,
      currentLabel: matched.isModified ? matched.currentLabel : rawDefault,
    };
  }

  return {
    ci: effectiveCi,
    key: `col_${effectiveCi}`,
    defaultLabel: normalizedText || `Cột ${effectiveCi + 1}`,
    currentLabel: normalizedText || `Cột ${effectiveCi + 1}`,
    isModified: false,
    isCustom: false,
  };
};

const resolveCellAlign = (
  cellAlignments,
  ri,
  ci,
  totalRows,
  isSchedule,
  gridCol,
) => {
  const effectiveCi = gridCol !== undefined ? gridCol : ci;
  const cellKey = `${ri},${effectiveCi}`;
  const direct = cellAlignments?.[cellKey] || cellAlignments?.[`${ri},${ci}`];
  if (direct) return direct;
  const isLastRow = ri === totalRows - 1;
  if (isLastRow && (cellAlignments?.[`-1,${effectiveCi}`] || cellAlignments?.[`-1,${ci}`]))
    return cellAlignments[`-1,${effectiveCi}`] || cellAlignments[`-1,${ci}`];
  if (isSchedule && ri >= 4 && !isLastRow) {
    for (let r = 4; r < totalRows; r++) {
      if (cellAlignments?.[`${r},${effectiveCi}`] || cellAlignments?.[`${r},${ci}`])
        return cellAlignments[`${r},${effectiveCi}`] || cellAlignments[`${r},${ci}`];
    }
  }
  return null;
};

export const InteractiveTableCell = ({
  cell,
  ri,
  ci,
  totalRows,
  numCols = 1,
  customPercentages,
  isKeyValue,
  isMatrix,
  isBorderless,
  isCheckbox,
  isLegend,
  isSchedule,
  cellAlignments,
  interactiveCellAlign,
  isSelected,
  showSinglePopover,
  onCellClick,
  onSelectAlign,
  onClearAlign,
  columnsMetadata,
  onUpdateColumnLabel,
  onResetColumnLabel,
  onClosePopover,
  activeResizeCol = null,
  onColumnResizeStart = null,
}) => {
  const cellKey = `${ri},${ci}`;
  const isLastRow = ri === totalRows - 1;
  const effectiveCi = cell.grid_col !== undefined ? cell.grid_col : ci;
  const currentAlign = resolveCellAlign(
    cellAlignments,
    ri,
    ci,
    totalRows,
    isSchedule,
    cell.grid_col,
  );
  const effectiveAlign = getEffectiveAlignment(
    isMatrix,
    currentAlign,
    cell.alignment,
  );
  const isScheduleActivityHeader = Boolean(
    isSchedule && ri === 1 && cell.colspan === 2 && effectiveCi >= 3
  );
  const isSpanningHeader = Boolean(
    cell.colspan && cell.colspan > 1 && !isScheduleActivityHeader
  );
  const isBadgeCell = /^\s*\(\d+\)\s*$/.test(cell.text || "");
  const isHeaderRow = ri === 0 || cell.is_header || isScheduleActivityHeader;

  const colMeta = isScheduleActivityHeader
    ? {
        ci: effectiveCi,
        key: `schedule_act_${Math.floor((effectiveCi - 3) / 2)}`,
        activityIndex: Math.floor((effectiveCi - 3) / 2),
        isScheduleActivity: true,
        defaultLabel: (cell.text || "").trim(),
        currentLabel: (cell.text || "").trim(),
        isModified: false,
        isCustom: false,
      }
    : resolveHeaderColumnMeta({
        isHeaderRow,
        isSpanningHeader,
        isBadgeCell,
        columnsMetadata,
        effectiveCi,
        cellText: cell.text,
      });

  const overrideText =
    colMeta && (colMeta.isCustom || colMeta.isModified)
      ? colMeta.currentLabel
      : undefined;

  const style = getInteractiveCellStyle({
    width: getCellWidth(customPercentages, isKeyValue, isMatrix, effectiveCi, cell.colspan || 1),
    minWidth: getCellMinWidth(
      isMatrix,
      Boolean(customPercentages || isKeyValue || isMatrix || isLegend),
      effectiveCi,
      isLegend,
    ),
    maxWidth: isMatrix ? (effectiveCi === 0 ? "60px" : "64px") : undefined,
    isBorderless,
    isCheckbox,
    isMatrix,
    isLegend,
    effectiveAlign,
    cell,
    isSelected,
  });

  const canResizeRight = Boolean(
    onColumnResizeStart && (cell.colspan || 1) === 1 && effectiveCi < numCols - 1
  );
  const isResizingThisCol = activeResizeCol === effectiveCi;

  return (
    <td
      rowSpan={cell.rowspan || 1}
      colSpan={cell.colspan || 1}
      onClick={
        interactiveCellAlign ? (e) => onCellClick(e, cellKey) : undefined
      }
      className={
        interactiveCellAlign
          ? "cursor-pointer select-none group relative transition-all"
          : canResizeRight
            ? "relative select-none"
            : undefined
      }
      style={style}
    >
      <CellInnerWrapper
        cell={cell}
        isMatrix={isMatrix}
        isCheckbox={isCheckbox}
        effectiveAlign={effectiveAlign}
        currentAlign={currentAlign}
        ri={ri}
        ci={ci}
        popoverOpen={showSinglePopover}
        interactiveCellAlign={interactiveCellAlign}
        onSelectAlign={(align) => onSelectAlign(cellKey, align, isLastRow, effectiveCi)}
        onClearAlign={() => onClearAlign(cellKey, isLastRow, effectiveCi)}
        colMeta={colMeta}
        overrideText={overrideText}
        onUpdateColumnLabel={onUpdateColumnLabel}
        onResetColumnLabel={onResetColumnLabel}
        onClosePopover={onClosePopover}
      />
      {canResizeRight && (
        <Tooltip title="Kéo viền để chỉnh tỷ lệ độ rộng các cột">
          <div
            data-testid={`col-resizer-${ri}-${effectiveCi}`}
            onClick={(e) => e.stopPropagation()}
            onMouseDown={(e) => onColumnResizeStart(e, effectiveCi)}
            className={`absolute top-0 -right-1 w-2 h-full cursor-col-resize z-20 ${
              isResizingThisCol ? "bg-blue-500/60" : "hover:bg-blue-400/50"
            }`}
          />
        </Tooltip>
      )}
    </td>
  );
};

export default InteractiveTableCell;
