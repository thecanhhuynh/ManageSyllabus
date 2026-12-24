import React, { useEffect, useState, useCallback } from "react";
import { Modal, Input, Spin, Empty, Pagination, Button, Tag } from "antd";
import { SearchOutlined, CheckCircleFilled } from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import StatusTag from "../../components/common/StatusTag";

const MODE_CONFIG = {
  studio: {
    title: "Chọn biểu mẫu để mở Template Studio",
    subtitle: "Chọn một biểu mẫu đề cương bên dưới để bắt đầu thiết kế cấu trúc và định dạng block.",
    confirmText: "Mở Studio",
    buildPath: (id) => `/specialist/templates/${id}/builder`,
  },
  header_footer: {
    title: "Chọn biểu mẫu để cấu hình Header, Footer & Chữ ký",
    subtitle: "Chọn biểu mẫu cần tùy chỉnh logo trường, tiêu ngữ, khung phụ lục và chữ ký cuối trang.",
    confirmText: "Mở cấu hình",
    buildPath: (id) => `/specialist/templates/${id}/builder?openHeaderFooter=1`,
  },
};

const TemplatePickerRow = ({ tpl, isSelected, onSelect, onDoubleClick }) => (
  <div
    role="button"
    tabIndex={0}
    onClick={() => onSelect(tpl.id)}
    onDoubleClick={() => onDoubleClick(tpl.id)}
    onKeyDown={(e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onSelect(tpl.id);
      }
    }}
    className={`px-4 py-3 rounded-[10px] border flex items-center justify-between gap-3 cursor-pointer transition-colors ${
      isSelected
        ? "border-[#1890ff] bg-[#eff6ff]"
        : "border-[#e2e8f0] bg-white hover:border-[#93c5fd] hover:bg-[#f8fafc]"
    }`}
  >
    <div className="min-w-0 flex flex-col gap-1">
      <div className="flex items-center gap-2 min-w-0">
        <span className="font-semibold text-[14px] text-[#1f2937] truncate">
          {tpl.name}
        </span>
        {tpl.version && (
          <Tag className="m-0 rounded-[6px] text-[11px] font-medium">
            {tpl.version}
          </Tag>
        )}
      </div>
      <div className="flex items-center gap-2">
        <StatusTag status={tpl.status} />
      </div>
    </div>
    {isSelected && (
      <CheckCircleFilled className="text-[#1890ff] text-[18px] shrink-0" />
    )}
  </div>
);

/**
 * Modal chọn biểu mẫu đề cương trước khi điều hướng vào Template Studio hoặc Cấu hình Header/Footer.
 */
const TemplatePickerModal = ({ open, mode = "studio", onClose, onSelectTemplate, onGoManage }) => {
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [selectedId, setSelectedId] = useState(null);

  const config = MODE_CONFIG[mode] || MODE_CONFIG.studio;

  const fetchTemplates = useCallback(async (targetPage = 1, query = "") => {
    setLoading(true);
    try {
      let url = `${endpoints["templates"]}?page=${targetPage}`;
      if (query.trim()) {
        url += `&q=${encodeURIComponent(query.trim())}`;
      }
      const res = await authApis().get(url);
      const data = res?.data;
      const list = data?.results || (Array.isArray(data) ? data : []);
      setTemplates(list);
      setTotal(typeof data?.count === "number" ? data.count : list.length);
      setPage(targetPage);
    } catch {
      setTemplates([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!open) {
      setSearchText("");
      setSelectedId(null);
      return undefined;
    }
    const timer = setTimeout(() => {
      fetchTemplates(1, searchText);
    }, 250);
    return () => clearTimeout(timer);
  }, [open, searchText, fetchTemplates]);

  const handleConfirm = (targetId = selectedId) => {
    if (!targetId) return;
    onSelectTemplate(config.buildPath(targetId));
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      width={620}
      destroyOnHidden
      title={
        <div className="pr-6">
          <div className="text-[16px] font-bold text-[#1f2937]">{config.title}</div>
          <div className="text-[12px] font-normal text-[#6b7280] mt-0.5">
            {config.subtitle}
          </div>
        </div>
      }
      footer={
        <div className="flex items-center justify-between gap-2 pt-2">
          <Button onClick={onGoManage} className="rounded-[8px]">
            Quản lý danh sách biểu mẫu
          </Button>
          <div className="flex items-center gap-2">
            <Button onClick={onClose} className="rounded-[8px]">
              Hủy
            </Button>
            <Button
              type="primary"
              disabled={!selectedId}
              onClick={() => handleConfirm(selectedId)}
              className="rounded-[8px] font-medium"
            >
              {config.confirmText}
            </Button>
          </div>
        </div>
      }
    >
      <div className="flex flex-col gap-3 mt-2">
        <Input
          allowClear
          prefix={<SearchOutlined className="text-[#9ca3af]" />}
          placeholder="Tìm kiếm biểu mẫu theo tên..."
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          className="rounded-[8px]"
        />

        <Spin spinning={loading}>
          {templates.length === 0 ? (
            <div className="py-8">
              <Empty description="Không tìm thấy biểu mẫu đề cương nào" />
            </div>
          ) : (
            <div className="flex flex-col gap-2 max-h-[340px] overflow-y-auto pr-1">
              {templates.map((tpl) => (
                <TemplatePickerRow
                  key={tpl.id}
                  tpl={tpl}
                  isSelected={selectedId === tpl.id}
                  onSelect={setSelectedId}
                  onDoubleClick={handleConfirm}
                />
              ))}
            </div>
          )}
        </Spin>

        {total > 10 && (
          <div className="flex justify-end pt-1">
            <Pagination
              size="small"
              current={page}
              pageSize={10}
              total={total}
              showSizeChanger={false}
              onChange={(nextPage) => fetchTemplates(nextPage, searchText)}
            />
          </div>
        )}
      </div>
    </Modal>
  );
};

export default TemplatePickerModal;
