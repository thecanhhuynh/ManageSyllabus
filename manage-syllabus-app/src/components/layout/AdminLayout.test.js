import React from "react";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminLayout from "./AdminLayout";

describe("AdminLayout", () => {
  test("renders admin sidebar navigation and highlights active admin route", () => {
    render(
      <MemoryRouter initialEntries={["/admin/faculties"]}>
        <AdminLayout>
          <div>Nội dung Khoa</div>
        </AdminLayout>
      </MemoryRouter>
    );

    expect(screen.getByText("Quản trị hệ thống")).toBeInTheDocument();
    expect(screen.getByText("Tổng quan (Dashboard)")).toBeInTheDocument();
    expect(screen.getByText("Nội dung Khoa")).toBeInTheDocument();

    const activeLink = screen.getByRole("link", { name: /Quản lý Khoa/i });
    expect(activeLink.className).toContain("bg-[#eff6ff]");
    expect(activeLink.className).toContain("text-[#1890ff]");
  });
});
