import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import BlockInlinePreview, { clearInlinePreviewCache } from "../BlockInlinePreview";
import { previewInlineBlock } from "../../../services/blockService";

jest.mock("../../../services/blockService", () => ({
  previewInlineBlock: jest.fn(),
}));

describe("BlockInlinePreview 2-tier client LRU cache", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    clearInlinePreviewCache();
  });

  test("caches identical preview params across remount and A->B->A toggles", async () => {
    previewInlineBlock
      .mockResolvedValueOnce({
        elements: [{ type: "paragraph", runs: [{ text: "Preview A" }] }],
      })
      .mockResolvedValueOnce({
        elements: [{ type: "paragraph", runs: [{ text: "Preview B" }] }],
      });

    const { rerender, unmount } = render(
      <BlockInlinePreview
        templateId={1}
        blockId={10}
        titleStyle={{ bold: true }}
        contentStyle={{ font_name: "Times New Roman" }}
        debounceMs={10}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Preview A")).toBeInTheDocument();
    });
    expect(previewInlineBlock).toHaveBeenCalledTimes(1);

    rerender(
      <BlockInlinePreview
        templateId={1}
        blockId={10}
        titleStyle={{ bold: true }}
        contentStyle={{ font_name: "Arial" }}
        debounceMs={10}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Preview B")).toBeInTheDocument();
    });
    expect(previewInlineBlock).toHaveBeenCalledTimes(2);

    rerender(
      <BlockInlinePreview
        templateId={1}
        blockId={10}
        titleStyle={{ bold: true }}
        contentStyle={{ font_name: "Times New Roman" }}
        debounceMs={10}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Preview A")).toBeInTheDocument();
    });
    expect(previewInlineBlock).toHaveBeenCalledTimes(2);

    unmount();

    render(
      <BlockInlinePreview
        templateId={1}
        blockId={10}
        titleStyle={{ bold: true }}
        contentStyle={{ font_name: "Times New Roman" }}
        debounceMs={10}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Preview A")).toBeInTheDocument();
    });
    expect(previewInlineBlock).toHaveBeenCalledTimes(2);
  });

  test("renders monochrome checkboxes and solid black 1px table borders", () => {
    const initialData = {
      elements: [
        {
          type: "table",
          borderless: true,
          is_checkbox: true,
          rows: [
            {
              cells: [
                { text: "x   Trực tiếp/FTF" },
                { text: "☐   Trực tuyến/Online" },
              ],
            },
          ],
        },
        {
          type: "table",
          borderless: false,
          rows: [
            {
              is_header: true,
              cells: [{ text: "Tổng số/Total", bold: true }],
            },
            {
              cells: [{ text: "6" }],
            },
          ],
        },
      ],
    };

    render(
      <BlockInlinePreview
        templateId={33}
        blockId={276}
        initialData={initialData}
      />,
    );

    expect(screen.getByLabelText("Đã chọn")).toHaveTextContent("x");
    expect(screen.getByLabelText("Chưa chọn")).toHaveTextContent("☐");
    expect(screen.getByText("Trực tiếp/FTF")).toBeInTheDocument();

    const dataCell = screen.getByText("6").closest("td");
    expect(dataCell).toHaveStyle({ border: "1px solid #000000" });
  });

  test("applies bold, italic, underline, color, and font size to selection checkbox labels", () => {
    const initialData = {
      elements: [
        {
          type: "table",
          borderless: true,
          is_checkbox: true,
          rows: [
            {
              cells: [
                {
                  text: "x Kiến thức ngành",
                  paragraphs: [
                    {
                      alignment: "LEFT",
                      line_spacing: 1.5,
                      runs: [
                        { text: "x\t", bold: false, italic: false, underline: false, color: "#1D4ED8", font_size_pt: 14 },
                        {
                          text: "Kiến thức ngành",
                          font_name: "Times New Roman",
                          font_size_pt: 14,
                          bold: true,
                          italic: true,
                          underline: true,
                          color: "#1D4ED8",
                        },
                      ],
                    },
                  ],
                },
              ],
            },
          ],
        },
      ],
    };

    render(
      <BlockInlinePreview
        templateId={33}
        blockId={280}
        initialData={initialData}
      />,
    );

    const labelEl = screen.getByText("Kiến thức ngành");
    expect(labelEl).toHaveStyle({
      fontWeight: "bold",
      fontStyle: "italic",
      textDecoration: "underline",
      fontSize: "14pt",
      color: "rgb(29, 78, 216)",
    });
  });

  test("renders exact chosen checked and unchecked symbols including X and □", () => {
    const initialData = {
      elements: [
        {
          type: "table",
          borderless: true,
          is_checkbox: true,
          rows: [
            {
              cells: [
                { text: "X\tTrực tuyến (Online)" },
                { text: "□\tHọc tập kết hợp" },
              ],
            },
          ],
        },
      ],
    };

    render(
      <BlockInlinePreview
        templateId={33}
        blockId={277}
        initialData={initialData}
      />,
    );

    expect(screen.getByLabelText("Đã chọn")).toHaveTextContent("X");
    expect(screen.getByLabelText("Chưa chọn")).toHaveTextContent("□");
    expect(screen.getByText("Học tập kết hợp")).toBeInTheDocument();
  });

  test("applies paddingLeft on indented table preview wrapper", () => {
    const initialData = {
      elements: [
        {
          type: "table",
          borderless: false,
          indent_left_pt: 15,
          rows: [
            { is_header: true, cells: [{ text: "Cột 1", bold: true }] },
            { cells: [{ text: "Giá trị mẫu" }] },
          ],
        },
      ],
    };

    render(
      <BlockInlinePreview
        templateId={1}
        blockId={50}
        initialData={initialData}
      />,
    );

    const tableEl = screen.getByText("Giá trị mẫu").closest("table");
    expect(tableEl.parentElement).toHaveStyle({ paddingLeft: "15pt" });
  });
});
