import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { authApis, endpoints } from "../../config/Apis";

const QUICK_ACCESS_GROUPS = [
  {
    title: "Danh mục Học thuật",
    description: "Khoa, Chuyên ngành, Môn học, CTĐT",
    path: "/admin/faculties",
  },
  {
    title: "Chuẩn đầu ra & Thuộc tính",
    description: "PLO, Nhóm thuộc tính, Đề cương theo CTĐT",
    path: "/admin/programs-learning-outcomes",
  },
  {
    title: "Phân quyền & Tài khoản",
    description: "Admin, Chuyên viên, Lãnh đạo Khoa, Giảng viên",
    path: "/admin/users",
  },
];

const extractTotalCount = (settledResult) => {
  if (settledResult.status !== "fulfilled") return "—";
  const data = settledResult.value?.data;
  if (typeof data?.count === "number") return data.count;
  if (Array.isArray(data?.results)) return data.results.length;
  if (Array.isArray(data)) return data.length;
  return "—";
};

/**
 * Bảng điều khiển tổng quan dành cho Quản trị viên theo thiết kế Figma (4 thẻ KPI + 3 nhóm truy cập nhanh).
 */
const AdminManagement = () => {
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    faculties: "—",
    majors: "—",
    subjects: "—",
    users: "—",
  });

  useEffect(() => {
    let isMounted = true;

    const loadOverviewStats = async () => {
      const api = authApis();
      const [facultiesRes, majorsRes, subjectsRes, usersRes] =
        await Promise.allSettled([
          api.get(`${endpoints["faculties"]}?page=1`),
          api.get(`${endpoints["majors"]}?page=1`),
          api.get(`${endpoints["subjects"]}?page=1`),
          api.get(`${endpoints["admin-users"]}?page=1`),
        ]);

      if (!isMounted) return;
      setStats({
        faculties: extractTotalCount(facultiesRes),
        majors: extractTotalCount(majorsRes),
        subjects: extractTotalCount(subjectsRes),
        users: extractTotalCount(usersRes),
      });
    };

    loadOverviewStats();
    return () => {
      isMounted = false;
    };
  }, []);

  const kpiCards = [
    { label: "Khoa đào tạo", value: stats.faculties, path: "/admin/faculties" },
    { label: "Chuyên ngành", value: stats.majors, path: "/admin/majors" },
    { label: "Môn học", value: stats.subjects, path: "/admin/subjects" },
    { label: "Tài khoản người dùng", value: stats.users, path: "/admin/users" },
  ];

  return (
    <div className="bg-white border border-[#e2e8f0] rounded-[12px] p-7 flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h1 className="text-[22px] font-bold text-[#1f2937] m-0">
          Bảng điều khiển Quản trị Hệ thống
        </h1>
        <p className="text-[14px] text-[#6b7280] m-0">
          Quản lý tập trung toàn bộ danh mục đào tạo, chương trình, PLO và tài khoản người dùng
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-[20px]">
        {kpiCards.map((item) => (
          <button
            key={item.path}
            type="button"
            onClick={() => navigate(item.path)}
            className="text-left bg-[#f8fafc] border border-[#e2e8f0] hover:border-[#1890ff] rounded-[10px] p-6 flex flex-col gap-2 cursor-pointer transition-colors"
          >
            <span className="text-[32px] font-bold text-[#1890ff] leading-tight">
              {item.value}
            </span>
            <span className="text-[14px] font-medium text-[#6b7280]">
              {item.label}
            </span>
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-[20px]">
        {QUICK_ACCESS_GROUPS.map((group) => (
          <button
            key={group.title}
            type="button"
            onClick={() => navigate(group.path)}
            className="text-left bg-[#eff6ff] border border-[#1890ff] hover:bg-blue-100/70 rounded-[10px] p-[20px] flex flex-col gap-2 cursor-pointer transition-colors"
          >
            <span className="text-[15px] font-bold text-[#1890ff]">
              {group.title}
            </span>
            <span className="text-[13px] text-[#1f2937]">
              {group.description}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
};

export default AdminManagement;
