import React from "react";
import {render, screen, fireEvent, waitFor} from "@testing-library/react";
import ApproveSyllabusModal from "../ApproveSyllabusModal";

describe("ApproveSyllabusModal", () => {
  const syllabusData = {
    name: "Đề cương CTDL & GT",
    faculty_name: "Khoa Công nghệ thông tin",
    lecturer_name: "Thị Trần",
  };

  test("renders two concise options without gray info box and submits saved signature", () => {
    const onConfirm = jest.fn();

    render(
      <ApproveSyllabusModal
        open
        onCancel={jest.fn()}
        onConfirm={onConfirm}
        confirmLoading={false}
        syllabusData={syllabusData}
        leaderSignature="/media/signatures/dean.png"
      />,
    );

    expect(
      screen.queryByText(/Khi phê duyệt, đề cương sẽ được ban hành chính thức/i),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", {name: /Tự ký/i})).toBeInTheDocument();
    expect(
      screen.getByRole("button", {name: /Chữ ký đã lưu/i}),
    ).toBeInTheDocument();
    expect(screen.getByAltText("Chữ ký đã lưu")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", {name: /Xác nhận phê duyệt/i}));
    expect(onConfirm).toHaveBeenCalledWith({signatureImage: null});
  });

  test("switches to draw mode and submits drawn canvas data URL", async () => {
    const onConfirm = jest.fn();
    const mockCtx = {
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo: jest.fn(),
      stroke: jest.fn(),
      clearRect: jest.fn(),
    };
    const origGetContext = HTMLCanvasElement.prototype.getContext;
    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    HTMLCanvasElement.prototype.getContext = jest.fn(() => mockCtx);
    HTMLCanvasElement.prototype.toDataURL = jest.fn(
      () => "data:image/png;base64,DRAWN_SIG",
    );

    try {
      render(
        <ApproveSyllabusModal
          open
          onCancel={jest.fn()}
          onConfirm={onConfirm}
          confirmLoading={false}
          syllabusData={syllabusData}
          leaderSignature="/media/signatures/dean.png"
        />,
      );

      fireEvent.click(screen.getByRole("button", {name: /Tự ký/i}));
      const canvas = screen.getByTestId("approve-signature-canvas");
      fireEvent.mouseDown(canvas, {clientX: 20, clientY: 20});
      fireEvent.mouseMove(canvas, {clientX: 60, clientY: 50});
      fireEvent.mouseUp(canvas);

      fireEvent.click(
        screen.getByText("Xác nhận phê duyệt").closest("button"),
      );

      await waitFor(() => {
        expect(onConfirm).toHaveBeenCalledWith({
          signatureImage: "data:image/png;base64,DRAWN_SIG",
        });
      });
    } finally {
      HTMLCanvasElement.prototype.getContext = origGetContext;
      HTMLCanvasElement.prototype.toDataURL = origToDataURL;
    }
  });
});
