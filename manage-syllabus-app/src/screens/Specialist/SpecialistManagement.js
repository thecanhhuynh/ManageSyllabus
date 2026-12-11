import React, {useEffect, useState} from "react";
import {useNavigate} from "react-router-dom";
import {authApis, endpoints} from "../../config/Apis";
import TemplatePickerModal from "./TemplatePickerModal";

/**
 * Bảng điều khiển Khu vực Chuyên viên Đào tạo theo thiết kế Figma (09 - Specialist Dashboard),
 * hiển thị số lượng biểu mẫu thực tế và lối tắt tới danh sách biểu mẫu, Template Studio, Header/Footer và Danh mục Lựa chọn.
 */
const SpecialistManagement = () => {
  const navigate = useNavigate();
  const [templateCount, setTemplateCount] = useState(null);
  const [attrGroupCount, setAttrGroupCount] = useState(null);
  const [pickerMode, setPickerMode] = useState(null);

  useEffect(() => {
    let isMounted = true;

    const loadOverview = async () => {
      const api = authApis();
      const [tplRes, attrRes] = await Promise.allSettled([
        api.get(`${endpoints["templates"]}?page=1`),
        api.get(endpoints["attribute-groups"]),
      ]);

      if (!isMounted) return;

      if (tplRes.status === "fulfilled") {
        const data = tplRes.value?.data;
        const list = data?.results || (Array.isArray(data) ? data : []);
        const count =
          typeof data?.count === "number" ? data.count : list.length;
        setTemplateCount(count);
      }

      if (attrRes.status === "fulfilled") {
        const data = attrRes.value?.data;
        const list = data?.results || (Array.isArray(data) ? data : []);
        setAttrGroupCount(
          typeof data?.count === "number" ? data.count : list.length,
        );
      }
    };

    loadOverview();
    return () => {
      isMounted = false;
    };
  }, []);

  const cards = [
    {
      title: "Quản lý Biểu mẫu Đề cương",
      description:
        "Tạo mới từ mẫu chuẩn, quản lý phiên bản v1.0 / v2.1 và ban hành đề cương.",
      meta:
        templateCount !== null
          ? `${templateCount} biểu mẫu đang hoạt động`
          : "Quản lý danh sách biểu mẫu",
      cta: "Mở danh sách →",
      onAction: () => navigate("/specialist/templates"),
    },
    {
      title: "Template Studio (Thiết kế Block)",
      description:
        "Kéo thả cấu trúc phần mục, định dạng font/bảng, kéo viền cột và xem trước DOCX.",
      meta: "Hỗ trợ Live Preview 300ms",
      cta: "Mở Studio →",
      onAction: () => setPickerMode("studio"),
    },
    {
      title: "Cấu hình Header, Footer & Chữ ký",
      description:
        "Tùy chỉnh logo trường, tiêu ngữ, khung phụ lục và bảng chữ ký cuối trang.",
      meta: "Đồng bộ toàn bộ file xuất",
      cta: "Cấu hình ngay →",
      onAction: () => setPickerMode("header_footer"),
    },
  ];

  return (
    <div className="w-full py-2 flex flex-col gap-6">
      <div>
        <h1 className="text-[24px] font-bold text-[#1f2937] m-0">
          Khu vực Chuyên viên Đào tạo
        </h1>
        <p className="text-[14px] text-[#6b7280] mt-2 mb-0">
          Thiết kế biểu mẫu đề cương chuẩn, cấu hình định dạng DOCX và ban hành tới toàn bộ giảng viên
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {cards.map((card) => (
          <div
            key={card.title}
            onClick={card.onAction}
            className="bg-white border border-[#e2e8f0] hover:border-[#1890ff] rounded-[12px] p-6 flex flex-col justify-between cursor-pointer transition-colors"
          >
            <div>
              <h2 className="text-[17px] font-bold text-[#1f2937] mt-0 mb-2">
                {card.title}
              </h2>
              <p className="text-[13px] text-[#6b7280] leading-relaxed mt-0 mb-[20px]">
                {card.description}
              </p>
            </div>

            <div className="flex flex-col items-start gap-3">
              <span className="text-[13px] font-semibold text-[#16a34a]">
                {card.meta}
              </span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  card.onAction();
                }}
                className="px-4 py-1.5 rounded-[8px] text-[13px] font-medium bg-[#eff6ff] text-[#1890ff] border border-[#93c5fd] hover:bg-[#1890ff] hover:text-white cursor-pointer transition-colors"
              >
                {card.cta}
              </button>
            </div>
          </div>
        ))}
      </div>

      <div
        onClick={() => navigate("/specialist/attribute-groups")}
        className="bg-white border border-[#e2e8f0] hover:border-[#1890ff] rounded-[12px] px-6 py-4 flex flex-wrap items-center justify-between gap-4 cursor-pointer transition-colors"
      >
        <div>
          <h3 className="text-[15px] font-bold text-[#1f2937] m-0">
            Danh mục Lựa chọn (Selection)
          </h3>
          <p className="text-[13px] text-[#6b7280] mt-1 mb-0">
            Quản lý các nhóm và giá trị lựa chọn dùng chung cho biểu mẫu đề cương (Ngôn ngữ, Phương thức giảng dạy...)
          </p>
        </div>
        <div className="flex items-center gap-4">
          {attrGroupCount !== null && (
            <span className="text-[13px] font-semibold text-[#16a34a]">
              {attrGroupCount} nhóm thuộc tính
            </span>
          )}
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              navigate("/specialist/attribute-groups");
            }}
            className="px-4 py-1.5 rounded-[8px] text-[13px] font-medium bg-[#eff6ff] text-[#1890ff] border border-[#93c5fd] hover:bg-[#1890ff] hover:text-white cursor-pointer transition-colors"
          >
            Quản lý danh mục →
          </button>
        </div>
      </div>

      <TemplatePickerModal
        open={Boolean(pickerMode)}
        mode={pickerMode || "studio"}
        onClose={() => setPickerMode(null)}
        onSelectTemplate={(path) => {
          setPickerMode(null);
          navigate(path);
        }}
        onGoManage={() => {
          setPickerMode(null);
          navigate("/specialist/templates");
        }}
      />
    </div>
  );
};

export default SpecialistManagement;
