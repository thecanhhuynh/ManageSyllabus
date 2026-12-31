import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { MyUserContext } from "../../../config/contexts/MyContext";
import DashboardHeader, {
  resolveUserDisplayName,
  resolveUserRoleTag,
  formatVietnameseDate,
} from "../DashboardHeader";

const renderWithUser = (user, props = {}) =>
  render(
    <MyUserContext.Provider value={[user, jest.fn()]}>
      <DashboardHeader {...props} />
    </MyUserContext.Provider>,
  );

describe("DashboardHeader helpers", () => {
  test("resolveUserDisplayName prioritizes full_name, name, combined name, then username", () => {
    expect(resolveUserDisplayName({ full_name: "Nguyễn Văn A", username: "nva" })).toBe(
      "Nguyễn Văn A",
    );
    expect(resolveUserDisplayName({ name: "Trần Thị B", username: "ttb" })).toBe(
      "Trần Thị B",
    );
    expect(
      resolveUserDisplayName({ last_name: "Lê", first_name: "Minh", username: "lm" }),
    ).toBe("Lê Minh");
    expect(resolveUserDisplayName({ username: "gv_khmt" })).toBe("gv_khmt");
    expect(resolveUserDisplayName(null)).toBe("bạn");
  });

  test("resolveUserRoleTag maps all 4 roles accurately", () => {
    expect(resolveUserRoleTag({ is_superuser: true }).label).toBe("Quản trị viên");
    expect(resolveUserRoleTag({ user_role: "admin" }).label).toBe("Quản trị viên");
    expect(resolveUserRoleTag({ user_role: "specialist" }).label).toBe(
      "Chuyên viên Đào tạo",
    );
    expect(resolveUserRoleTag({ lecturer: { is_leader: true } }).label).toBe(
      "Lãnh đạo Khoa",
    );
    expect(resolveUserRoleTag({ user_role: "lecturer" }).label).toBe("Giảng viên");
    expect(resolveUserRoleTag({ user_role: "lecturer" }, "specialist").label).toBe(
      "Chuyên viên Đào tạo",
    );
  });

  test("formatVietnameseDate formats weekday and DD/MM/YYYY in Vietnamese", () => {
    const sampleDate = new Date(2026, 11, 31);
    expect(formatVietnameseDate(sampleDate)).toBe("Thứ Năm, ngày 31/12/2026");
  });
});

describe("DashboardHeader component", () => {
  test("renders personalized greeting, role tag, and quick stats separated by dot", () => {
    renderWithUser(
      { name: "Nguyễn Hồng Anh", user_role: "specialist" },
      { stats: ["3 biểu mẫu đang dùng", "", null, "1 bản nháp"] },
    );

    expect(screen.getByText("Xin chào, Nguyễn Hồng Anh")).toBeInTheDocument();
    expect(screen.getByText("Chuyên viên Đào tạo")).toBeInTheDocument();
    expect(
      screen.getByText("3 biểu mẫu đang dùng · 1 bản nháp"),
    ).toBeInTheDocument();
  });

  test("falls back to username and Vietnamese date when name and stats are absent", () => {
    renderWithUser(
      { username: "truongkhoa_cntt", lecturer: { is_leader: true } },
      { stats: [], fallbackDate: new Date(2026, 11, 31) },
    );

    expect(screen.getByText("Xin chào, truongkhoa_cntt")).toBeInTheDocument();
    expect(screen.getByText("Lãnh đạo Khoa")).toBeInTheDocument();
    expect(screen.getByText("Thứ Năm, ngày 31/12/2026")).toBeInTheDocument();
  });

  test("renders primaryAction button and triggers onClick", () => {
    const onCreate = jest.fn();
    renderWithUser(
      { name: "Phạm Minh Tuấn", user_role: "admin" },
      {
        stats: ["4 khoa", "12 môn học"],
        primaryAction: {
          label: "Quản lý tài khoản",
          onClick: onCreate,
        },
        extraActions: <button type="button">Làm mới</button>,
      },
    );

    expect(screen.getByText("Quản trị viên")).toBeInTheDocument();
    expect(screen.getByText("Làm mới")).toBeInTheDocument();

    const primaryBtn = screen.getByRole("button", { name: "Quản lý tài khoản" });
    fireEvent.click(primaryBtn);
    expect(onCreate).toHaveBeenCalledTimes(1);
  });
});
