import React from "react";
import { Layout, Typography } from "antd";

const { Footer } = Layout;
const { Text } = Typography;

/**
 * Chân trang toàn cục đồng bộ hệ thống màu ManageSyllabus (surface trắng, viền slate-200, nhận diện HCMOU).
 */
export const AppFooter = () => (
  <Footer
    style={{
      background: "#ffffff",
      borderTop: "1px solid #e2e8f0",
      padding: "20px 32px",
      marginTop: "auto",
    }}
  >
    <div className="max-w-[1600px] mx-auto w-full flex flex-col md:flex-row items-center justify-between gap-3">
      <div className="flex items-center gap-2.5">
        <div
          className="flex items-center justify-center shrink-0"
          style={{
            width: 28,
            height: 28,
            backgroundColor: "#1890ff",
            borderRadius: 7,
            color: "#ffffff",
            fontWeight: 700,
            fontSize: 14,
          }}
        >
          H
        </div>
        <div className="flex flex-col text-left">
          <Text strong style={{ color: "#1f2937", fontSize: 13, lineHeight: 1.25 }}>
            ManageSyllabus
          </Text>
          <Text style={{ color: "#64748b", fontSize: 12, lineHeight: 1.25 }}>
            Hệ thống Quản lý Đề cương Môn học · Trường Đại học Mở TP. Hồ Chí Minh
          </Text>
        </div>
      </div>

      <Text style={{ color: "#94a3b8", fontSize: 12 }}>
        © {new Date().getFullYear()} ManageSyllabus · HCMOU
      </Text>
    </div>
  </Footer>
);

export default AppFooter;
