import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AttributeGroupFormModal from "../AttributeGroupFormModal";
import { authApis } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    "attribute-groups": "/attribute-groups/",
    "attribute-group-detail": (id) => `/attribute-groups/${id}/`,
  },
}));

describe("AttributeGroupFormModal", () => {
  afterEach(() => {
    jest.clearAllMocks();
  });

  test("adds chip values and submits create payload with custom submit label", async () => {
    const postMock = jest.fn().mockResolvedValue({
      data: { id: 99, name: "Hình thức thực tập", attribute_values: [{ id: 1, name_value: "Tại doanh nghiệp" }] },
    });
    authApis.mockReturnValue({ post: postMock });
    const onSuccess = jest.fn();

    render(
      <AttributeGroupFormModal
        open
        onCancel={jest.fn()}
        onSuccess={onSuccess}
        submitLabel="Tạo & Chọn"
      />,
    );

    const nameInput = screen.getByPlaceholderText(/Hình thức giảng dạy/i);
    fireEvent.change(nameInput, { target: { value: "Hình thức thực tập" } });

    const valueInput = screen.getByPlaceholderText(/Trực tiếp tại lớp/i);
    fireEvent.change(valueInput, { target: { value: "Tại doanh nghiệp" } });
    fireEvent.click(screen.getByText("Thêm").closest("button"));

    expect(screen.getByText("Tại doanh nghiệp")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Tạo & Chọn").closest("button"));

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith("/attribute-groups/", {
        name: "Hình thức thực tập",
        values: ["Tại doanh nghiệp"],
      });
    });
    expect(onSuccess).toHaveBeenCalledWith(
      expect.objectContaining({ id: 99, name: "Hình thức thực tập" }),
    );
  });

  test("validates at least one value before creating", async () => {
    const postMock = jest.fn();
    authApis.mockReturnValue({ post: postMock });

    render(
      <AttributeGroupFormModal open onCancel={jest.fn()} onSuccess={jest.fn()} />,
    );

    fireEvent.change(screen.getByPlaceholderText(/Hình thức giảng dạy/i), {
      target: { value: "Nhóm rỗng" },
    });
    fireEvent.click(screen.getByText("Tạo nhóm").closest("button"));

    await waitFor(() => {
      expect(
        screen.getByText(/Vui lòng thêm ít nhất 1 giá trị cho nhóm danh mục!/i),
      ).toBeInTheDocument();
    });
    expect(postMock).not.toHaveBeenCalled();
  });
});
