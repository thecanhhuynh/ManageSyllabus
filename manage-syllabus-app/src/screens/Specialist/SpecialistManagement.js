import React, {useEffect, useState} from "react";
import {useNavigate} from "react-router-dom";
import {PlusOutlined} from "@ant-design/icons";
import {authApis, endpoints} from "../../config/Apis";
import DashboardHeader from "../../components/common/DashboardHeader";
import TemplatePickerModal from "./TemplatePickerModal";

const isTemplatePublished = (item) =>
  Boolean(
    item?.status === "Published" ||
      item?.is_active ||
      item?.layout_published_at,
  );

const buildSpecialistStats = (templateStats, attrGroupCount) => {
  const stats = [];
  if (templateStats?.isComplete) {
    stats.push(`${templateStats.published} biểu mẫu đang dùng`);
    if (templateStats.draft > 0) {
      stats.push(`${templateStats.draft} bản nháp`);
    }
  } else if (templateStats) {
    stats.push(`${templateStats.total} biểu mẫu đề cương`);
  }
  if (attrGroupCount !== null) {
    stats.push(`${attrGroupCount} nhóm lựa chọn`);
  }
  return stats;
};

const SpecialistManagement = () => {
  const navigate = useNavigate();
  const [templateStats, setTemplateStats] = useState(null);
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
        const total =
          typeof data?.count === "number" ? data.count : list.length;
        const isComplete = total <= list.length;
        const published = list.filter(isTemplatePublished).length;
        setTemplateStats({
          total,
          published,
          draft: Math.max(0, total - published),
          isComplete,
        });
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

  const templateCount = templateStats ? templateStats.total : null;
  const quickStats = buildSpecialistStats(templateStats, attrGroupCount);

  const cards = [
    {
      title: "Quản lý Biểu mẫu Đề cương",
      description:
        "Tạo mới từ mẫu chuẩn, quản lý các phiên bản và ban hành đề cương tới giảng viên.",
      meta:
        templateCount !== null
          ? `${templateCount} biểu mẫu đang hoạt động`
          : "Quản lý danh sách biểu mẫu",
      cta: "Mở danh sách →",
      onAction: () => navigate("/specialist/templates"),
    },
    {
      title: "Thiết kế bố cục biểu mẫu",
      description:
        "Kéo thả sắp xếp phần lớn, mục con, chỉnh phông chữ, kéo chỉnh tỷ lệ cột và xem trước tệp Word.",
      meta: "Xem trước trực tiếp ngay khi chỉnh",
      cta: "Mở trình thiết kế →",
      onAction: () => setPickerMode("studio"),
    },
    {
      title: "Đầu trang, chân trang & chữ ký",
      description:
        "Tùy chỉnh biểu trưng trường, quốc hiệu, khung số phụ lục và khối chữ ký cuối trang.",
      meta: "Áp dụng đồng bộ khi xuất tệp Word",
      cta: "Cấu hình ngay →",
      onAction: () => setPickerMode("header_footer"),
    },
  ];

  return (
    <div className="w-full py-2 flex flex-col gap-6">
      <DashboardHeader
        stats={quickStats}
        primaryAction={{
          label: "Tạo biểu mẫu mới",
          icon: <PlusOutlined />,
          onClick: () => navigate("/specialist/templates"),
        }}
      />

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
            Danh mục Lựa chọn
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
