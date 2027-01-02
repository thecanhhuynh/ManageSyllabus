import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AcademicCatalogPanel from "../AcademicCatalogPanel";
import { authApis } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    "type-assessments": "/type-assessments/",
    "type-assessment-detail": (id) => `/type-assessments/${id}/`,
    "schedule-groups": "/schedule-groups/",
    "schedule-group-detail": (id) => `/schedule-groups/${id}/`,
    "type-materials": "/type-learning-materials/",
    "type-material-detail": (id) => `/type-learning-materials/${id}/`,
    "type-requirements": "/type-requirements/",
    "type-requirement-detail": (id) => `/type-requirements/${id}/`,
  },
}));

describe("AcademicCatalogPanel", () => {
  afterEach(() => {
    jest.clearAllMocks();
  });

  test("loads all 4 catalogs, disables delete on in-use items, and allows adding new item", async () => {
    const getMock = jest.fn((url) => {
      if (url.startsWith("/type-assessments/")) {
        return Promise.resolve({
          data: [
            { id: 1, name: "Đánh giá quá trình (Formative)", usage_count: 5 },
            { id: 4, name: "Đánh giá", usage_count: 0 },
          ],
        });
      }
      return Promise.resolve({ data: [] });
    });
    const postMock = jest.fn().mockResolvedValue({
      data: { id: 9, name: "Đánh giá thực hành", usage_count: 0 },
    });
    authApis.mockReturnValue({ get: getMock, post: postMock });

    render(<AcademicCatalogPanel />);

    await waitFor(() => {
      expect(screen.getByText("Đánh giá quá trình (Formative)")).toBeInTheDocument();
    });

    expect(screen.getByText("Đang dùng (5 đề cương)")).toBeInTheDocument();
    expect(screen.getByText("Chưa dùng")).toBeInTheDocument();

    const deleteButtons = screen.getAllByText("Xóa").map((el) => el.closest("button"));
    expect(deleteButtons[0]).toBeDisabled();
    expect(deleteButtons[1]).not.toBeDisabled();

    const addInput = screen.getByPlaceholderText(/Đánh giá thực hành/i);
    fireEvent.change(addInput, { target: { value: "Đánh giá thực hành" } });
    fireEvent.click(screen.getByText("Thêm giá trị").closest("button"));

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith("/type-assessments/", {
        name: "Đánh giá thực hành",
      });
    });
    expect(screen.getByText("Đánh giá thực hành")).toBeInTheDocument();
  });
});
