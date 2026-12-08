import React, { useContext } from "react";
import {
  Layout,
  Avatar,
  Dropdown,
  Typography,
  message,
} from "antd";
import {
  UserOutlined,
  LoginOutlined,
  UserAddOutlined,
  LogoutOutlined,
  SettingOutlined,
  CheckSquareOutlined,
} from "@ant-design/icons";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { MyUserContext } from "../../config/contexts/MyContext";
import NotificationBell from "./NotificationBell";

const { Header } = Layout;
const { Text } = Typography;

/**
 * Lấy tối đa 2 chữ cái viết tắt từ họ tên hoặc tên đăng nhập để hiển thị trên avatar.
 */
const getUserInitials = (user) => {
  const displayName = (user?.name || user?.username || "").trim();
  if (!displayName) return "";
  const parts = displayName.split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
};

/**
 * Thanh điều hướng đầu trang hiển thị logo, liên kết điều hướng theo vai trò, chuông thông báo và menu tài khoản.
 */
export const AppHeader = () => {
  const [user, dispatch] = useContext(MyUserContext);
  const nav = useNavigate();
  const { pathname } = useLocation();
  const isLoginPage = pathname === "/login";
  const isRegisterPage = pathname === "/register";
  const isApprovalsPage = pathname === "/approvals";

  /**
   * Đăng xuất tài khoản hiện tại và điều hướng người dùng về trang đăng nhập.
   */
  const logout = async () => {
    try {
      dispatch({ type: "logout" });
      nav("/login");
      message.success("Đăng xuất thành công");
    } catch {
      message.error("Đăng xuất thất bại");
    }
  };

  const isFacultyLeader = Boolean(
    user?.lecturer?.is_leader ||
    user?.is_superuser ||
    user?.user_role === "admin"
  );

  const userMenuItems = [
    {
      key: "profile",
      icon: <SettingOutlined />,
      label: "Hồ sơ cá nhân",
      onClick: () => nav("/profile"),
    },
    ...(isFacultyLeader
      ? [
          {
            key: "approvals",
            icon: <CheckSquareOutlined />,
            label: "Phê duyệt đề cương Khoa",
            onClick: () => nav("/approvals"),
          },
        ]
      : []),
    {
      type: "divider",
    },
    {
      key: "logout",
      icon: <LogoutOutlined />,
      danger: true,
      label: "Đăng xuất",
      onClick: () => logout(),
    },
  ];

  const homeRoute =
    {
      admin: "/admin",
      specialist: "/specialist",
    }[user?.user_role] || "/";

  const userInitials = getUserInitials(user);

  return (
    <Header
      className="flex items-center justify-between"
      style={{
        background: "#ffffff",
        padding: "0 32px",
        height: "76px",
        lineHeight: "normal",
        boxShadow: "0 1px 2px rgba(15, 23, 42, 0.04)",
        borderBottom: "1px solid #e2e8f0",
        position: "sticky",
        top: 0,
        zIndex: 1000,
      }}
    >
      <div className="flex items-center">
        <Link
          to={homeRoute}
          className="flex items-center gap-3 transition-opacity hover:opacity-85"
          style={{ textDecoration: "none" }}
        >
          <div
            className="flex items-center justify-center shrink-0"
            style={{
              width: 42,
              height: 42,
              backgroundColor: "#1890ff",
              borderRadius: 10,
              color: "#ffffff",
              fontWeight: 700,
              fontSize: 22,
            }}
          >
            H
          </div>
          <div className="flex flex-col gap-0.5">
            <Text
              strong
              style={{
                color: "#1f2937",
                fontSize: 16,
                lineHeight: 1.2,
              }}
            >
              ManageSyllabus
            </Text>
            <Text
              style={{
                fontSize: 11,
                color: "#6b7280",
                fontWeight: 400,
                lineHeight: 1.2,
              }}
            >
              Hệ thống Quản lý Đề cương HCMOU
            </Text>
          </div>
        </Link>

        {user && (
          <div className="hidden md:flex items-center gap-2 ml-8">
            <button
              type="button"
              onClick={() => nav(homeRoute)}
              className={`inline-flex items-center h-9 px-3.5 rounded-[8px] text-[13px] transition-colors cursor-pointer select-none ${
                pathname === homeRoute
                  ? "bg-[#eff6ff] text-[#1890ff] font-semibold border border-[#91caff]"
                  : "bg-transparent text-[#4b5563] font-medium border border-transparent hover:bg-[#f8fafc] hover:text-[#1890ff]"
              }`}
            >
              Trang chủ
            </button>
            {isFacultyLeader && (
              <button
                type="button"
                onClick={() => nav("/approvals")}
                className={`inline-flex items-center gap-1.5 h-9 px-3.5 rounded-[8px] text-[13px] font-semibold transition-colors cursor-pointer select-none ${
                  isApprovalsPage
                    ? "bg-[#16a34a] text-white border border-[#16a34a]"
                    : "bg-[#f0fdf4] text-[#16a34a] border border-[#bbf7d0] hover:bg-[#dcfce7] hover:border-[#16a34a]"
                }`}
              >
                <CheckSquareOutlined className="text-[14px]" />
                <span>Phê duyệt đề cương</span>
              </button>
            )}
          </div>
        )}
      </div>

      <div className="flex items-center">
        {user === null ? (
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => nav("/login")}
              className={`inline-flex items-center gap-2 h-9 px-4 rounded-[8px] text-[13px] transition-colors cursor-pointer select-none ${
                isLoginPage
                  ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                  : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
              }`}
            >
              <LoginOutlined className="text-[14px]" />
              <span>Đăng nhập</span>
            </button>

            <button
              type="button"
              onClick={() => nav("/register")}
              className={`inline-flex items-center gap-2 h-9 px-4 rounded-[8px] text-[13px] transition-colors cursor-pointer select-none ${
                isRegisterPage || !isLoginPage
                  ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff] hover:bg-[#096dd9]"
                  : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
              }`}
            >
              <UserAddOutlined className="text-[14px]" />
              <span>Đăng ký</span>
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-4">
            <NotificationBell user={user} />
            <Dropdown
              menu={{ items: userMenuItems }}
              trigger={["click"]}
              placement="bottomRight"
            >
              <div
                className="flex items-center gap-2.5 cursor-pointer transition-colors bg-[#f1f5f9] hover:bg-slate-200/80 rounded-full"
                style={{ padding: "6px 14px 6px 8px" }}
              >
                {user?.avatar ? (
                  <Avatar
                    src={user.avatar}
                    size={30}
                    style={{ flexShrink: 0 }}
                  />
                ) : (
                  <div
                    className="flex items-center justify-center rounded-full shrink-0"
                    style={{
                      width: 30,
                      height: 30,
                      backgroundColor: "#1890ff",
                      color: "#ffffff",
                      fontSize: 12,
                      fontWeight: 700,
                      lineHeight: 1,
                    }}
                  >
                    {userInitials || <UserOutlined />}
                  </div>
                )}
                <Text
                  className="hidden sm:inline"
                  style={{
                    fontSize: 13,
                    fontWeight: 500,
                    color: "#1f2937",
                    lineHeight: 1.2,
                  }}
                >
                  {user?.name || user?.username || "Giảng viên"}
                </Text>
              </div>
            </Dropdown>
          </div>
        )}
      </div>
    </Header>
  );
};

export default AppHeader;
