import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import TemplatePickerModal from "../TemplatePickerModal";
import { authApis } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    templates: "/templates/",
  },
}));

describe("TemplatePickerModal", () => {
  const mockGet = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    authApis.mockReturnValue({ get: mockGet });
    mockGet.mockResolvedValue({
      data: {
        count: 2,
        results: [
          { id: 1, name: "Template 2025", version: "v1.0", status: "Published" },
          { id: 2, name: "Template 2026", version: "v2.0", status: "Draft" },
        ],
      },
    });
  });

  test("navigates to selected template studio path when mode is studio", async () => {
    const onSelectTemplate = jest.fn();
    render(
      <TemplatePickerModal
        open
        mode="studio"
        onClose={jest.fn()}
        onSelectTemplate={onSelectTemplate}
        onGoManage={jest.fn()}
      />
    );

    const item = await screen.findByText("Template 2026");
    fireEvent.click(item);
    fireEvent.click(screen.getByRole("button", { name: "Mở trình thiết kế" }));

    expect(onSelectTemplate).toHaveBeenCalledWith("/specialist/templates/2/builder");
  });

  test("navigates to selected template header_footer path when mode is header_footer", async () => {
    const onSelectTemplate = jest.fn();
    render(
      <TemplatePickerModal
        open
        mode="header_footer"
        onClose={jest.fn()}
        onSelectTemplate={onSelectTemplate}
        onGoManage={jest.fn()}
      />
    );

    const item = await screen.findByText("Template 2025");
    fireEvent.doubleClick(item);

    await waitFor(() => {
      expect(onSelectTemplate).toHaveBeenCalledWith(
        "/specialist/templates/1/builder?openHeaderFooter=1"
      );
    });
  });
});
