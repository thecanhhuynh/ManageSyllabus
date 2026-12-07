import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import CloTagSelector from "./CloTagSelector";

const SAMPLE_OPTIONS = [
  { value: 1, label: "CLO1.1 - Thiết kế OOP", tagLabel: "CLO1.1" },
  { value: 2, label: "CLO1.2 - Xây dựng API", tagLabel: "CLO1.2" },
  { value: 3, label: "CLO2.1 - Làm việc nhóm", tagLabel: "CLO2.1" },
];

describe("CloTagSelector", () => {
  test("renders selected CLO pills and removes one when clicking delete", () => {
    const handleChange = jest.fn();
    render(
      <CloTagSelector
        selectedIds={[1, 2]}
        options={SAMPLE_OPTIONS}
        onChange={handleChange}
      />
    );

    expect(screen.getByText("CLO1.1")).toBeInTheDocument();
    expect(screen.getByText("CLO1.2")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Xóa CLO1.1" }));
    expect(handleChange).toHaveBeenCalledWith([2]);
  });

  test("hides add and remove buttons when disabled", () => {
    render(
      <CloTagSelector
        selectedIds={[1]}
        options={SAMPLE_OPTIONS}
        disabled
      />
    );

    expect(screen.getByText("CLO1.1")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Xóa CLO1.1" })).toBeNull();
    expect(screen.queryByText("CLO")).toBeNull();
  });
});
