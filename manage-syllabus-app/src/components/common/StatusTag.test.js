import React from "react";
import { render, screen } from "@testing-library/react";
import StatusTag from "./StatusTag";

describe("StatusTag", () => {
  test("renders default Vietnamese labels for known statuses", () => {
    const { rerender } = render(<StatusTag status="approved" />);
    expect(screen.getByText("Đã phê duyệt")).toBeInTheDocument();

    rerender(<StatusTag status="published" />);
    expect(screen.getByText("Đã ban hành")).toBeInTheDocument();

    rerender(<StatusTag status="pending" />);
    expect(screen.getByText("Chờ phê duyệt")).toBeInTheDocument();

    rerender(<StatusTag status="draft" />);
    expect(screen.getByText("Bản nháp")).toBeInTheDocument();
  });

  test("supports custom label override", () => {
    render(<StatusTag status="approved" label="Đã lưu" />);
    expect(screen.getByText("Đã lưu")).toBeInTheDocument();
  });
});
