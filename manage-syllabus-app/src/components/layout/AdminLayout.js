import React from "react";
import { Link, useLocation } from "react-router-dom";

const ADMIN_NAV_ITEMS = [
  { path: "/admin", label: "Tổng quan (Dashboard)", exact: true },
  { path: "/admin/faculties", label: "Quản lý Khoa" },
  { path: "/admin/majors", label: "Quản lý Chuyên ngành" },
  { path: "/admin/subjects", label: "Quản lý Môn học" },
  { path: "/admin/training-programs", label: "Chương trình Đào tạo" },
  { path: "/admin/programs-learning-outcomes", label: "Chuẩn đầu ra (PLO)" },
  { path: "/admin/attribute-groups", label: "Nhóm thuộc tính" },
  { path: "/admin/users", label: "Quản lý Người dùng" },
];

const isNavItemActive = (pathname, item) => {
  if (item.exact) return pathname === item.path;
  return pathname === item.path || pathname.startsWith(`${item.path}/`);
};

/**
 * Khung bố cục 2 cột dùng chung cho khu vực Quản trị (Sidebar điều hướng dọc + nội dung chính).
 */
const AdminLayout = ({ children }) => {
  const { pathname } = useLocation();

  return (
    <div className="ms-admin-layout">
      <aside
        aria-label="Điều hướng quản trị hệ thống"
        className="ms-admin-sidebar"
      >
        <div className="px-3.5 pb-2.5 text-[12px] font-bold text-[#9ca3af] uppercase tracking-wider">
          Quản trị hệ thống
        </div>
        <nav className="ms-admin-sidebar-nav">
          {ADMIN_NAV_ITEMS.map((item) => {
            const active = isNavItemActive(pathname, item);
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`block px-3.5 py-2.5 rounded-[8px] text-[14px] no-underline transition-colors ${
                  active
                    ? "bg-[#eff6ff] text-[#1890ff] font-semibold"
                    : "bg-white text-[#1f2937] hover:bg-slate-50 font-normal"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </aside>

      <main className="flex-1 min-w-0 w-full">{children}</main>
    </div>
  );
};

export default AdminLayout;
