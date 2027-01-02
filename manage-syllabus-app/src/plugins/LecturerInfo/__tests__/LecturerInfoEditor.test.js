import React from "react";
import { render, screen } from "@testing-library/react";
import LecturerInfoEditor from "../LecturerInfoEditor";
import { useSyllabusStore } from "../../../store/useSyllabusStore";
import { useCustomColumns } from "../../custom_columns";

jest.mock("../../../store/useSyllabusStore", () => ({
  useSyllabusStore: jest.fn(),
}));

jest.mock("../../custom_columns", () => {
  const actual = jest.requireActual("../../custom_columns");
  return {
    ...actual,
    useCustomColumns: jest.fn(),
  };
});

describe("LecturerInfoEditor", () => {
  const mockStore = (refData = {}) => {
    useSyllabusStore.mockImplementation((selector) =>
      selector({
        labelOverrides: {},
        localBlocks: {
          lecturer_info: { data: { reference_data: refData } },
        },
      }),
    );
  };

  afterEach(() => {
    jest.clearAllMocks();
  });

  test("keeps single-row layout when total fields <= 6 (5 standard + 1 custom)", () => {
    mockStore({ first_name: "Nguyễn Văn", last_name: "An", email: "an@ou.edu.vn" });
    useCustomColumns.mockReturnValue({
      columns: [{ id: 1, column_label: "Ghi chú", column_type: "text" }],
      customValues: { "1_1": "Trực tiếp" },
      updateCustomValue: jest.fn(),
    });

    render(<LecturerInfoEditor item={{ code: "lecturer_info" }} />);

    expect(screen.getByDisplayValue("Nguyễn Văn")).toBeInTheDocument();
    expect(screen.getByText("Ghi chú")).toBeInTheDocument();
    expect(screen.queryByText(/Thông tin bổ sung/i)).not.toBeInTheDocument();
  });

  test("splits custom fields into 2-column CustomFieldsGrid when total fields > 6 and unifies empty placeholder", () => {
    mockStore({});
    useCustomColumns.mockReturnValue({
      columns: [
        { id: 1, column_label: "Ghi chú", column_type: "text" },
        { id: 2, column_label: "Học vị", column_type: "text" },
      ],
      customValues: {},
      updateCustomValue: jest.fn(),
    });

    render(<LecturerInfoEditor item={{ code: "lecturer_info" }} />);

    expect(screen.getAllByPlaceholderText("Chưa cập nhật")).toHaveLength(5);
    expect(screen.getByText(/Thông tin bổ sung \(2\/10 mục\)/i)).toBeInTheDocument();
    expect(screen.getByText("Ghi chú")).toBeInTheDocument();
    expect(screen.getByText("Học vị")).toBeInTheDocument();
  });
});
