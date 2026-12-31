import React from "react";
import { Button, Tag } from "antd";
import { useAuth } from "../../config/contexts/MyContext";

const ROLE_TAG_CONFIG = {
  admin: { label: "Quản trị viên", color: "volcano" },
  specialist: { label: "Chuyên viên Đào tạo", color: "purple" },
  faculty_leader: { label: "Lãnh đạo Khoa", color: "geekblue" },
  lecturer: { label: "Giảng viên", color: "blue" },
};

const VIETNAMESE_WEEKDAYS = [
  "Chủ Nhật",
  "Thứ Hai",
  "Thứ Ba",
  "Thứ Tư",
  "Thứ Năm",
  "Thứ Sáu",
  "Thứ Bảy",
];

export const resolveUserDisplayName = (user) => {
  if (!user) return "bạn";
  const directName = (user.full_name || user.name || "").trim();
  if (directName) return directName;
  const combinedName = `${user.last_name || ""} ${user.first_name || ""}`.trim();
  if (combinedName) return combinedName;
  return (user.username || "").trim() || "bạn";
};

export const resolveUserRoleTag = (user, roleOverride = null) => {
  if (roleOverride && ROLE_TAG_CONFIG[roleOverride]) {
    return ROLE_TAG_CONFIG[roleOverride];
  }
  if (user?.is_superuser || user?.user_role === "admin") {
    return ROLE_TAG_CONFIG.admin;
  }
  if (user?.user_role === "specialist") {
    return ROLE_TAG_CONFIG.specialist;
  }
  if (user?.lecturer?.is_leader) {
    return ROLE_TAG_CONFIG.faculty_leader;
  }
  return ROLE_TAG_CONFIG.lecturer;
};

export const formatVietnameseDate = (date = new Date()) => {
  const safeDate =
    date instanceof Date && !Number.isNaN(date.getTime()) ? date : new Date();
  const weekday = VIETNAMESE_WEEKDAYS[safeDate.getDay()];
  const day = String(safeDate.getDate()).padStart(2, "0");
  const month = String(safeDate.getMonth() + 1).padStart(2, "0");
  const year = safeDate.getFullYear();
  return `${weekday}, ngày ${day}/${month}/${year}`;
};

const buildSubtitleText = (stats, fallbackDate) => {
  if (Array.isArray(stats)) {
    const validStats = stats
      .map((item) => (typeof item === "string" ? item.trim() : ""))
      .filter(Boolean);
    if (validStats.length > 0) {
      return validStats.join(" · ");
    }
  }
  return formatVietnameseDate(fallbackDate);
};

const DashboardHeader = ({
  role = null,
  stats = [],
  primaryAction = null,
  extraActions = null,
  fallbackDate,
  className = "",
}) => {
  const { user } = useAuth();
  const displayName = resolveUserDisplayName(user);
  const roleTag = resolveUserRoleTag(user, role);
  const subtitle = buildSubtitleText(stats, fallbackDate);

  return (
    <div
      className={`flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 ${className}`.trim()}
    >
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-[22px] sm:text-[24px] font-bold text-[#1f2937] m-0 leading-tight">
            {`Xin chào, ${displayName}`}
          </h1>
          <Tag
            color={roleTag.color}
            className="m-0 rounded-full px-2.5 py-0.5 text-[12px] font-medium border-0"
          >
            {roleTag.label}
          </Tag>
        </div>
        <p className="text-[13px] sm:text-[14px] text-[#6b7280] mt-1.5 mb-0">
          {subtitle}
        </p>
      </div>

      {(extraActions || primaryAction) && (
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {extraActions}
          {primaryAction && (
            <Button
              type="primary"
              icon={primaryAction.icon}
              onClick={primaryAction.onClick}
              disabled={primaryAction.disabled}
              loading={primaryAction.loading}
              style={primaryAction.style}
              className={`h-10 px-5 rounded-[8px] font-semibold ${primaryAction.className || ""}`.trim()}
            >
              {primaryAction.label}
            </Button>
          )}
        </div>
      )}
    </div>
  );
};

export default DashboardHeader;
