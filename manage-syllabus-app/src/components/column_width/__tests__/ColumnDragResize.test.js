import React from "react";
import { render, fireEvent } from "@testing-library/react";
import { resizeAdjacentWeights } from "../widthHelpers";
import { TableRenderer } from "../../block_preview/table/TablePreviewRenderer";
import { BlockLivePreviewPane } from "../../block_styler";

jest.mock("../../block_preview", () => ({
  BlockInlinePreview: () => <div data-testid="mock-inline-preview" />,
}));

describe("resizeAdjacentWeights", () => {
  test("increases left column and decreases right column while keeping total sum", () => {
    const result = resizeAdjacentWeights([4, 4, 4], 0, 0.1);
    expect(result).toEqual([5.2, 2.8, 4]);
    expect(result.reduce((a, b) => a + b, 0)).toBeCloseTo(12, 5);
  });

  test("clamps column width to minimum percentage threshold", () => {
    const result = resizeAdjacentWeights([4, 4, 4], 0, -0.9, 5);
    expect(result[0]).toBeCloseTo(0.6, 1);
    expect(result[1]).toBeCloseTo(7.4, 1);
    expect(result[2]).toBe(4);
  });

  test("handles guard clauses for invalid inputs", () => {
    expect(resizeAdjacentWeights([12], 0, 0.2)).toEqual([12]);
    expect(resizeAdjacentWeights([6, 6], 1, 0.2)).toEqual([6, 6]);
    expect(resizeAdjacentWeights([6, 6], -1, 0.2)).toEqual([6, 6]);
  });
});

describe("TableRenderer column border drag resize", () => {
  beforeEach(() => {
    jest.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      cb();
      return 1;
    });
    jest.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  const sampleTable = {
    type: "table",
    rows: [
      {
        is_header: true,
        cells: [
          { text: "STT", colspan: 1, rowspan: 1 },
          { text: "Nội dung", colspan: 1, rowspan: 1 },
          { text: "Ghi chú", colspan: 1, rowspan: 1 },
        ],
      },
      {
        is_header: false,
        cells: [
          { text: "1", colspan: 1, rowspan: 1 },
          { text: "Bài 1", colspan: 1, rowspan: 1 },
          { text: "OK", colspan: 1, rowspan: 1 },
        ],
      },
    ],
  };

  test("drags column border on preview table and commits new formula", () => {
    const onColumnWidthChange = jest.fn();
    const { getByTestId, queryByTestId, container } = render(
      <TableRenderer
        table={sampleTable}
        columnWidthFormula="4 4 4"
        onColumnWidthChange={onColumnWidthChange}
        interactiveCellAlign
      />
    );

    const tableEl = container.querySelector("table");
    tableEl.getBoundingClientRect = () => ({ width: 600, height: 100, top: 0, left: 0 });

    const resizer = getByTestId("col-resizer-0-0");
    expect(queryByTestId("col-resizer-0-2")).toBeNull();

    fireEvent.mouseDown(resizer, { clientX: 200 });
    fireEvent.mouseMove(document, { clientX: 260 });
    fireEvent.mouseUp(document);

    expect(onColumnWidthChange).toHaveBeenCalledTimes(1);
    expect(onColumnWidthChange).toHaveBeenCalledWith("5.2 2.8 4");
  });

  test("does not render column resizers on borderless or legend tables", () => {
    const legendTable = { ...sampleTable, borderless: true, is_legend: true };
    const { queryByTestId } = render(
      <TableRenderer
        table={legendTable}
        columnWidthFormula="4 4 4"
        onColumnWidthChange={jest.fn()}
      />
    );
    expect(queryByTestId("col-resizer-0-0")).toBeNull();
  });
});

describe("BlockLivePreviewPane reset column width button", () => {
  test("renders and triggers reset callback for TABLE blocks", () => {
    const onResetColumnWidth = jest.fn();
    const { getByText } = render(
      <BlockLivePreviewPane
        block={{ id: 1, config: {} }}
        resolvedTemplateId={1}
        isTableBlock
        displayType="TABLE"
        onResetColumnWidth={onResetColumnWidth}
      />
    );
    fireEvent.click(getByText("Đặt lại tỷ lệ cột"));
    expect(onResetColumnWidth).toHaveBeenCalledTimes(1);
  });

  test("hides reset button when not in TABLE display mode", () => {
    const { queryByText } = render(
      <BlockLivePreviewPane
        block={{ id: 1, config: {} }}
        resolvedTemplateId={1}
        isTableBlock
        displayType="TEXT"
        onResetColumnWidth={jest.fn()}
      />
    );
    expect(queryByText("Đặt lại tỷ lệ cột")).toBeNull();
  });
});
