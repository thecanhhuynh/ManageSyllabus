import React, { useState, useRef, useMemo } from "react";
import InteractiveTableCell from "./InteractiveTableCell";
import { BatchAlignmentBar } from "./CellAlignmentPopover";
import {
  getPercentages,
  getMinTableWidth,
} from "./TablePreviewHelpers";
import { parseWeights } from "../../column_width/widthHelpers";
import { useColumnDragResize } from "../../column_width/useColumnDragResize";

const resolveInitialWeights = (formula, percentages, numCols) => {
  const parsed = parseWeights(formula);
  if (parsed.length === numCols) return parsed;
  if (Array.isArray(percentages) && percentages.length === numCols) {
    return percentages.map((p) => Number(((p / 100) * 12).toFixed(1)));
  }
  return Array(numCols).fill(Number((12 / Math.max(numCols, 1)).toFixed(1)));
};

export const useTableSelection = (
  cellAlignments,
  onCellAlignmentChange,
  totalRows = 0,
) => {
  const [selectedCells, setSelectedCells] = useState([]);
  const [singlePopoverCell, setSinglePopoverCell] = useState(null);

  const handleCellClick = (e, cellKey) => {
    e.stopPropagation();
    if (e.ctrlKey || e.metaKey) {
      setSinglePopoverCell(null);
      setSelectedCells((prev) => (prev.includes(cellKey) ? prev.filter((k) => k !== cellKey) : [...prev, cellKey]));
      return;
    }
    const isAlreadySingle = selectedCells.length === 1 && selectedCells[0] === cellKey;
    setSelectedCells(isAlreadySingle ? [] : [cellKey]);
    setSinglePopoverCell(isAlreadySingle ? null : cellKey);
  };

  const handleBatchAlign = (align) => {
    if (!onCellAlignmentChange || selectedCells.length === 0) return;
    const next = { ...(cellAlignments || {}) };
    selectedCells.forEach((key) => {
      next[key] = align;
      const [rowStr, colStr] = String(key).split(",");
      if (totalRows > 0 && Number(rowStr) === totalRows - 1 && colStr !== undefined) {
        next[`-1,${colStr}`] = align;
      }
    });
    onCellAlignmentChange(next);
  };

  const handleBatchClear = () => {
    if (!onCellAlignmentChange || selectedCells.length === 0) return;
    const next = { ...(cellAlignments || {}) };
    selectedCells.forEach((key) => {
      delete next[key];
      delete next[`-1,${key.split(",")[1]}`];
    });
    onCellAlignmentChange(next);
  };

  return { selectedCells, setSelectedCells, singlePopoverCell, setSinglePopoverCell, handleCellClick, handleBatchAlign, handleBatchClear };
};

export const TableRowsRenderer = ({
  rows,
  customPercentages,
  isKeyValue,
  isMatrix,
  isBorderless,
  isCheckbox,
  isLegend,
  isSchedule,
  cellAlignments,
  interactiveCellAlign,
  selectedCells,
  singlePopoverCell,
  onCellClick,
  onSelectAlign,
  onClearAlign,
  columnsMetadata,
  onUpdateColumnLabel,
  onResetColumnLabel,
  onClosePopover,
  numCols,
  activeResizeCol,
  onColumnResizeStart,
}) => (
  <>
    {rows.map((row, ri) => {
      let runningGridCol = 0;
      return (
        <tr key={ri}>
          {row.cells.map((cell, ci) => {
            if (cell.v_merge_continue) return null;
            const computedGridCol = cell.grid_col !== undefined ? cell.grid_col : runningGridCol;
            runningGridCol += (cell.colspan || 1);
            const enrichedCell = cell.grid_col !== undefined ? cell : { ...cell, grid_col: computedGridCol };
            const cellKey = `${ri},${ci}`;
            return (
              <InteractiveTableCell
                key={ci}
                cell={enrichedCell}
                ri={ri}
                ci={ci}
                totalRows={rows.length}
                numCols={numCols}
                customPercentages={customPercentages}
                isKeyValue={isKeyValue}
                isMatrix={isMatrix}
                isBorderless={isBorderless}
                isCheckbox={isCheckbox}
                isLegend={isLegend}
                isSchedule={isSchedule}
                cellAlignments={cellAlignments}
                interactiveCellAlign={interactiveCellAlign}
                isSelected={selectedCells.includes(cellKey)}
                showSinglePopover={singlePopoverCell === cellKey && selectedCells.length === 1}
                onCellClick={onCellClick}
                onSelectAlign={onSelectAlign}
                onClearAlign={onClearAlign}
                columnsMetadata={columnsMetadata}
                onUpdateColumnLabel={onUpdateColumnLabel}
                onResetColumnLabel={onResetColumnLabel}
                onClosePopover={onClosePopover}
                activeResizeCol={activeResizeCol}
                onColumnResizeStart={onColumnResizeStart}
              />
            );
          })}
        </tr>
      );
    })}
  </>
);

export const TableRenderer = ({
  table,
  columnWidthFormula,
  onColumnWidthChange = null,
  interactiveCellAlign = false,
  cellAlignments = {},
  onCellAlignmentChange,
  columnsMetadata = null,
  onUpdateColumnLabel = null,
  onResetColumnLabel = null,
}) => {
  const tableRef = useRef(null);
  const totalRows = table?.rows?.length || 0;
  const { selectedCells, setSelectedCells, singlePopoverCell, setSinglePopoverCell, handleCellClick, handleBatchAlign, handleBatchClear } =
    useTableSelection(cellAlignments, onCellAlignmentChange, totalRows);

  const hasRows = Boolean(table && table.rows);
  const isLegend = Boolean(
    hasRows && (
      table.is_legend || table.rows?.[0]?.cells?.[0]?.text?.toLowerCase().includes("không đáp ứng")
    )
  );
  const isBorderless = Boolean(hasRows && (table.borderless || isLegend));
  const isCheckbox = Boolean(hasRows && table.is_checkbox);
  const isMatrix = Boolean(
    hasRows && (
      table.is_matrix || (
        table.rows?.[0]?.cells?.[0]?.text?.trim()?.toLowerCase() === "clos" &&
        table.rows?.[0]?.cells?.slice(1).some((c) => (c.text || "").toLowerCase().includes("plo"))
      )
    )
  );
  const isSchedule = Boolean(
    hasRows && (
      table.is_schedule ||
      (table.rows?.[3]?.cells?.[0]?.text?.includes("(1)") && table.rows?.[0]?.cells?.length >= 5) ||
      table.rows?.[0]?.cells?.[0]?.text?.toLowerCase()?.includes("tuần/buổi")
    )
  );
  const indentLeftPt = Number(table?.indent_left_pt || 0);
  const isCenterTable =
    indentLeftPt <= 0 &&
    (isMatrix || isLegend || (table?.alignment || "").toLowerCase() === "center");
  const numCols = hasRows
    ? Math.max(...(table.rows || []).map((r) => (r.cells || []).reduce((acc, c) => acc + (c.colspan || 1), 0)), 1)
    : 1;
  const isKeyValue = numCols === 2 && !isBorderless && !isMatrix && !isSchedule;
  const customPercentages = getPercentages(isBorderless, isMatrix, columnWidthFormula, numCols);
  const canResizeColumns = Boolean(onColumnWidthChange && !isBorderless && !isMatrix && !isLegend && numCols >= 2);
  const baseWeights = useMemo(
    () => resolveInitialWeights(columnWidthFormula, customPercentages, numCols),
    [columnWidthFormula, customPercentages, numCols]
  );
  const { dragPercentages, activeIndex, startResize } = useColumnDragResize({
    containerRef: tableRef,
    weights: baseWeights,
    disabled: !canResizeColumns,
    onCommit: onColumnWidthChange,
  });

  if (!hasRows) return null;

  const effectivePercentages = dragPercentages || customPercentages;
  const minTableWidth = isLegend ? "auto" : isCheckbox ? "100%" : isSchedule ? "900px" : getMinTableWidth(isBorderless, isMatrix, numCols);
  const isFixedLayout = Boolean(isCheckbox || effectivePercentages || isKeyValue || isMatrix);

  return (
    <div
      className={`overflow-x-auto custom-thin-scrollbar ${isBorderless && !isCheckbox ? "w-auto my-1" : "w-full my-2 pb-1"}`}
      style={
        indentLeftPt > 0
          ? { paddingLeft: `${indentLeftPt}pt`, boxSizing: "border-box" }
          : undefined
      }
    >
      {interactiveCellAlign && selectedCells.length > 1 && (
        <BatchAlignmentBar count={selectedCells.length} onAlign={handleBatchAlign} onClear={handleBatchClear} onDeselect={() => setSelectedCells([])} />
      )}
      <table ref={tableRef} style={{ width: isCheckbox ? "100%" : (isBorderless || isMatrix ? "auto" : "100%"), minWidth: minTableWidth, borderCollapse: "collapse", tableLayout: isFixedLayout ? "fixed" : "auto", margin: isCenterTable ? "0 auto" : undefined }}>
        <tbody>
          <TableRowsRenderer
            rows={table.rows}
            customPercentages={effectivePercentages}
            isKeyValue={isKeyValue}
            isMatrix={isMatrix}
            isBorderless={isBorderless}
            isCheckbox={isCheckbox}
            isLegend={isLegend}
            isSchedule={isSchedule}
            cellAlignments={cellAlignments}
            interactiveCellAlign={interactiveCellAlign}
            selectedCells={selectedCells}
            singlePopoverCell={singlePopoverCell}
            onCellClick={handleCellClick}
            onSelectAlign={(key, align, isLastRow, ci) => {
              if (!onCellAlignmentChange) return;
              const next = { ...(cellAlignments || {}) };
              next[key] = align;
              if (isLastRow && ci !== undefined) next[`-1,${ci}`] = align;
              onCellAlignmentChange(next);
              setSinglePopoverCell(null);
            }}
            onClearAlign={(key, isLastRow, ci) => {
              if (!onCellAlignmentChange) return;
              const next = { ...(cellAlignments || {}) };
              delete next[key];
              if (isLastRow && ci !== undefined) delete next[`-1,${ci}`];
              if (isSchedule && !isLastRow && ci !== undefined) {
                for (let r = 4; r < table.rows.length; r++) {
                  delete next[`${r},${ci}`];
                }
              }
              onCellAlignmentChange(next);
              setSinglePopoverCell(null);
            }}
            columnsMetadata={columnsMetadata}
            onUpdateColumnLabel={onUpdateColumnLabel}
            onResetColumnLabel={onResetColumnLabel}
            onClosePopover={() => setSinglePopoverCell(null)}
            numCols={numCols}
            activeResizeCol={activeIndex}
            onColumnResizeStart={canResizeColumns ? startResize : null}
          />
        </tbody>
      </table>
    </div>
  );
};

export default TableRenderer;
