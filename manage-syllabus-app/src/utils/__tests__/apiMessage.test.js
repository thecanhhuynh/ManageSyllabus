import { getApiErrorMessage, getApiSuccessMessage } from "../apiMessage";

describe("apiMessage helpers", () => {
  test("getApiSuccessMessage reads res.data.msg, plain string, and fallback for 204", () => {
    expect(getApiSuccessMessage({ data: { msg: "Lưu thành công!" } })).toBe(
      "Lưu thành công!",
    );
    expect(getApiSuccessMessage({ data: "Nhân bản đề cương thành công" })).toBe(
      "Nhân bản đề cương thành công",
    );
    expect(getApiSuccessMessage({ status: 204, data: "" }, "Xóa thành công!")).toBe(
      "Xóa thành công!",
    );
  });

  test("getApiErrorMessage reads err_msg, Spring Boot string, field errors, and network error", () => {
    expect(
      getApiErrorMessage({ response: { data: { err_msg: "Đang bị khóa." } } }),
    ).toBe("Đang bị khóa.");
    expect(
      getApiErrorMessage({ response: { data: "Mẫu đang được ban hành." } }),
    ).toBe("Mẫu đang được ban hành.");
    expect(
      getApiErrorMessage({ response: { data: { name: ["Trường này bắt buộc."] } } }),
    ).toBe("name: Trường này bắt buộc.");
    expect(getApiErrorMessage({ message: "Network Error" })).toContain(
      "Không thể kết nối đến máy chủ",
    );
    expect(
      getApiErrorMessage({ message: "Request failed with status code 500" }),
    ).toBe("Yêu cầu thất bại (mã lỗi 500). Vui lòng thử lại.");
    expect(
      getApiErrorMessage({ message: "timeout of 10000ms exceeded" }),
    ).toContain("Quá thời gian chờ phản hồi từ máy chủ");
    expect(getApiErrorMessage({}, "Fallback lỗi")).toBe("Fallback lỗi");
  });
});
