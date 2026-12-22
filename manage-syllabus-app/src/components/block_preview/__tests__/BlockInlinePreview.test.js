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
});
