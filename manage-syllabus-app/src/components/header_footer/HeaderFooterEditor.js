import React, { useState, useEffect, useMemo } from "react";
import { Button, Space, message, Spin } from "antd";
import { isEqual } from "lodash";
import {
  SaveOutlined,
  ReloadOutlined,
  UndoOutlined,
} from "@ant-design/icons";
import HeaderFooterService from "../../services/headerFooterService";
import { getApiErrorMessage, getApiSuccessMessage } from "../../utils/apiMessage";
import HeaderFormTab from "./tabs/HeaderFormTab";
import FooterFormTab from "./tabs/FooterFormTab";
import HeaderFooterPreview from "./HeaderFooterPreview";
import {
  DEFAULT_CONFIG,
  normalizeHeaderConfig,
  normalizeFooterConfig,
} from "./config/headerFooterDefaults";
import { validateDateLine } from "./config/headerFooterValidator";

/**
 * Trình chỉnh sửa Header/Footer (logo, tiêu đề đầu trang, dòng ngày tháng và các cột chữ ký) cho template DOCX.
 */
export const HeaderFooterEditor = ({ templateId, onUpdated, onClose }) => {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const [activeTab, setActiveTab] = useState("header");
  const [activeColIdx, setActiveColIdx] = useState(0);
  const [header, setHeader] = useState(DEFAULT_CONFIG.header);
  const [footer, setFooter] = useState(DEFAULT_CONFIG.footer);
  const [initialConfig, setInitialConfig] = useState(null);

  const loadData = async () => {
    if (!templateId) return;
    try {
      setLoading(true);
      const res = await HeaderFooterService.getHeaderFooter(templateId);
      if (res) {
        const normHeader = normalizeHeaderConfig(res);
        const normFooter = normalizeFooterConfig(res);
        setHeader(normHeader);
        setFooter(normFooter);
        setInitialConfig({ header: normHeader, footer: normFooter });
      }
    } catch {
      message.error("Không thể tải cấu hình đầu trang và chân trang.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [templateId]);

  const isDirty = useMemo(() => {
    if (!initialConfig) return false;
    return !isEqual(header, initialConfig.header) || !isEqual(footer, initialConfig.footer);
  }, [header, footer, initialConfig]);

  const handleSave = async () => {
    if (!templateId || !isDirty) return;

    const dateLineText = footer?.date_line?.text;
    const dateValidation = validateDateLine(dateLineText);
    if (!dateValidation.isValid) {
      message.error(dateValidation.error);
      return;
    }

    try {
      setSaving(true);
      const payload = { header, footer };
      const res = await HeaderFooterService.updateHeaderFooter(templateId, payload);
      message.success(getApiSuccessMessage(res, "Lưu cấu hình đầu trang và chân trang thành công!"));
      setInitialConfig({ header, footer });
      if (onUpdated) onUpdated(payload);
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lưu cấu hình đầu trang và chân trang thất bại."));
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    setHeader(DEFAULT_CONFIG.header);
    setFooter(DEFAULT_CONFIG.footer);
    message.info("Đã khôi phục cấu hình đầu trang và chân trang mặc định.");
  };

  const handleUploadLogo = async (file) => {
    const isImage = file.type.startsWith("image/");
    if (!isImage) {
      message.error("Chỉ chấp nhận tệp hình ảnh (PNG, JPG, WEBP)!");
      return false;
    }
    const isLt5M = file.size / 1024 / 1024 <= 5;
    if (!isLt5M) {
      message.error("Dung lượng tệp tối đa là 5MB!");
      return false;
    }

    try {
      setUploadingLogo(true);
      const res = await HeaderFooterService.uploadLogo(templateId, file);
      if (res?.logo_url) {
        setHeader((prev) => ({ ...prev, logo_url: res.logo_url }));
        message.success("Tải lên logo thành công!");
      }
    } catch (err) {
      message.error(getApiErrorMessage(err, "Tải lên logo thất bại"));
    } finally {
      setUploadingLogo(false);
    }
    return false;
  };

  const handleDeleteLogo = async () => {
    try {
      setUploadingLogo(true);
      await HeaderFooterService.deleteLogo(templateId);
      setHeader((prev) => ({ ...prev, logo_url: null }));
      message.success("Đã xóa logo");
    } catch (err) {
      message.error(getApiErrorMessage(err, "Xóa logo thất bại"));
    } finally {
      setUploadingLogo(false);
    }
  };

  return (
    <div className="bg-white flex flex-col h-full overflow-hidden rounded-[12px]">
      <div className="flex flex-wrap justify-between items-center gap-3 px-6 py-4 border-b border-[#e2e8f0] bg-white select-none">
        <h3 className="text-[20px] font-bold text-[#1f2937] m-0">
          Chỉnh sửa Header, Footer &amp; Bảng chữ ký
        </h3>

        <Space size="small">
          <Button
            icon={<UndoOutlined />}
            onClick={handleReset}
            className="h-9 rounded-[8px] font-medium"
          >
            Khôi phục
          </Button>
          <Button
            icon={<ReloadOutlined />}
            onClick={loadData}
            loading={loading}
            className="h-9 rounded-[8px] font-medium"
          >
            Tải lại
          </Button>
          {onClose && (
            <Button
              onClick={onClose}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Đóng
            </Button>
          )}
          <Button
            type="primary"
            icon={<SaveOutlined />}
            onClick={handleSave}
            loading={saving}
            disabled={!isDirty}
            className="h-9 px-4 rounded-[8px] font-medium"
          >
            Lưu cấu hình
          </Button>
        </Space>
      </div>

      <Spin spinning={loading} wrapperClassName="flex-1 overflow-hidden">
        <div className="flex flex-col lg:flex-row gap-6 p-6 bg-[#f8fafc] h-[78vh] max-h-[820px] overflow-hidden">
          <div className="w-full lg:w-[460px] shrink-0 flex flex-col bg-white border border-[#e2e8f0] rounded-[12px] overflow-hidden">
            <div className="p-4 pb-3 border-b border-[#e2e8f0] flex items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveTab("header")}
                className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
                  activeTab === "header"
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                Đầu trang (Header)
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("footer")}
                className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
                  activeTab === "footer"
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                Chân trang &amp; Chữ ký (Footer)
              </button>
            </div>

            <div className="flex-1 overflow-y-auto custom-thin-scrollbar p-4 space-y-4">
              {activeTab === "header" ? (
                <HeaderFormTab
                  header={header}
                  setHeader={setHeader}
                  onUploadLogo={handleUploadLogo}
                  onDeleteLogo={handleDeleteLogo}
                  uploadingLogo={uploadingLogo}
                />
              ) : (
                <FooterFormTab
                  footer={footer}
                  setFooter={setFooter}
                  activeColIdx={activeColIdx}
                  setActiveColIdx={setActiveColIdx}
                />
              )}
            </div>
          </div>

          <div className="flex-1 min-w-0 flex flex-col bg-white border border-[#e2e8f0] rounded-[12px] p-4 overflow-hidden">
            <HeaderFooterPreview
              header={header}
              footer={footer}
              activeTab={activeTab}
              activeColIdx={activeColIdx}
              onSelectColIdx={setActiveColIdx}
            />
          </div>
        </div>
      </Spin>
    </div>
  );
};

export default HeaderFooterEditor;
