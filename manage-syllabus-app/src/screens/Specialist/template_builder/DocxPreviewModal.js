import React from "react";
import { Modal, Button, Spin } from "antd";
import {
  FileWordOutlined,
  DownloadOutlined,
  ReloadOutlined,
  EyeOutlined,
} from "@ant-design/icons";

/**
 * Modal xem trước tổng thể file DOCX được render trực tiếp từ backend theo thiết kế Figma.
 */
const DocxPreviewModal = ({
  open,
  onClose,
  templateName = "",
  templateVersion = "",
  previewUrl,
  hasRendered,
  actionLoading,
  onRenderDocx,
  onDownloadDocx,
  docxContainerRef,
}) => {
  const titleSuffix = [templateName, templateVersion].filter(Boolean).join(" ");
  const modalTitle = titleSuffix
    ? `Bản xem trước DOCX — ${titleSuffix}`
    : "Bản xem trước DOCX";

  return (
    <Modal
      open={open}
      onCancel={onClose}
      width="min(92vw, 1180px)"
      centered
      zIndex={1100}
      footer={null}
      styles={{
        header: { marginBottom: 16 },
        body: { padding: 0, overflow: "hidden" },
      }}
      title={
        <div className="flex flex-wrap items-center justify-between gap-3 pr-8">
          <span className="text-[18px] font-bold text-[#1f2937] truncate">
            {modalTitle}
          </span>
          <div className="flex items-center gap-2 shrink-0">
            <Button
              icon={<ReloadOutlined />}
              onClick={() => onRenderDocx && onRenderDocx({ force: true })}
              loading={actionLoading}
              className="h-9 px-4 rounded-[8px] font-medium text-[#1f2937]"
            >
              Làm mới bản xem trước
            </Button>
            <Button
              type="primary"
              icon={<DownloadOutlined />}
              onClick={onDownloadDocx}
              disabled={!previewUrl}
              style={{
                backgroundColor: previewUrl ? "#16a34a" : undefined,
                borderColor: previewUrl ? "#16a34a" : undefined,
              }}
              className="h-9 px-4 rounded-[8px] font-semibold"
            >
              Tải xuống .docx
            </Button>
          </div>
        </div>
      }
    >
      <Spin spinning={actionLoading} description="Đang tạo bản xem trước DOCX...">
        <div className="bg-[#f1f5f9] rounded-[12px] p-4 h-[76vh] min-h-[520px] flex flex-col">
          {!hasRendered && !actionLoading && (
            <div className="flex-1 flex flex-col items-center justify-center bg-white rounded-[10px] border border-dashed border-[#cbd5e1] p-8 text-center">
              <FileWordOutlined className="text-[40px] text-[#94a3b8] mb-3" />
              <p className="text-[14px] text-[#4b5563] font-medium mb-4">
                Chưa có bản xem trước DOCX.
              </p>
              <Button
                type="primary"
                icon={<EyeOutlined />}
                onClick={() => onRenderDocx && onRenderDocx()}
                loading={actionLoading}
                className="h-9 px-4 rounded-[8px] font-medium"
              >
                Render DOCX ngay
              </Button>
            </div>
          )}

          <div
            className={`docx-preview-scroll-container flex-1 overflow-auto rounded-[10px] ${
              !hasRendered ? "hidden" : "block"
            }`}
          >
            <div
              ref={docxContainerRef}
              className="docx-preview-container"
              style={{
                margin: "0 auto",
                width: "max-content",
                minWidth: "100%",
              }}
            />
          </div>
        </div>
      </Spin>
    </Modal>
  );
};

export default DocxPreviewModal;
