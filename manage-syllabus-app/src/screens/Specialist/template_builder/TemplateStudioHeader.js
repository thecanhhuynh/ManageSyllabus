import React, { useEffect, useState } from "react";
import {
  Button,
  Input,
  Modal,
  Tooltip,
} from "antd";
import { StatusTag } from "../../../components/common";
import {
  ArrowLeftOutlined,
  SaveOutlined,
  SendOutlined,
  EyeOutlined,
  PlusOutlined,
  FileWordOutlined,
  FormatPainterOutlined,
  UndoOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined,
  LoadingOutlined,
  ReloadOutlined,
  WarningOutlined,
} from "@ant-design/icons";

/**
 * Thẻ hiển thị trạng thái đồng bộ lưu trữ của đề cương mẫu (đang lưu, chưa lưu, lỗi, đã lưu).
 */
const SyncStatusTag = ({ status }) => {
  if (status === "syncing") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-medium bg-[#eff6ff] text-[#1890ff] border border-[#93c5fd]">
        <LoadingOutlined spin /> Đang lưu...
      </span>
    );
  }
  if (status === "unsaved") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-medium bg-[#fffbeb] text-[#d97706] border border-[#fcd34d]">
        <ClockCircleOutlined /> Chưa lưu thay đổi
      </span>
    );
  }
  if (status === "error") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-medium bg-[#fef2f2] text-[#ef4444] border border-[#fca5a5]">
        <CloseCircleOutlined /> Lỗi lưu trữ
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-medium bg-[#f0fdf4] text-[#16a34a] border border-[#86efac]">
      <CheckCircleOutlined /> Đã lưu
    </span>
  );
};

/**
 * Thanh tiêu đề và công cụ chính của Template Studio (đổi tên mẫu, xem trước DOCX, lưu, ban hành và định dạng hàng loạt).
 */
const TemplateStudioHeader = ({
  templateName,
  version,
  publishedAt,
  isPublished: isPublishedProp,
  syncStatus,
  hasUnsavedChanges,
  actionLoading,
  canRollback,
  undoCount = 0,
  onBack,
  onReload,
  onSaveManual,
  onUpdateTemplateName,
  onOpenAddMainModal,
  onOpenHeaderFooterModal,
  onOpenBulkSpacingModal,
  onRollbackBulkSpacing,
  onOpenDocxPreview,
  publishSyllabusesCount = 0,
  onPublish,
}) => {
  const [localName, setLocalName] = useState(templateName || "");

  useEffect(() => {
    setLocalName(templateName || "");
  }, [templateName]);

  const canSave = Boolean(
    hasUnsavedChanges ?? (syncStatus === "unsaved" || syncStatus === "error"),
  );
  const isPublished = Boolean(isPublishedProp || publishedAt);

  const getSaveTooltipTitle = () => {
    if (!isPublished) {
      return canSave
        ? "Lưu bản nháp đề cương mẫu (chưa ban hành)"
        : "Không có thay đổi cần lưu";
    }
    return canSave
      ? "Lưu và gửi thông báo cập nhật đến các đề cương"
      : "Không có thay đổi cấu trúc hoặc định dạng cần thông báo";
  };

  const handleBlur = () => {
    if (localName.trim() === templateName) return;
    onUpdateTemplateName(localName.trim());
  };

  const handleKeyDown = (e) => {
    if (e.key !== "Enter") return;
    e.target.blur();
  };

  return (
    <div className="bg-white p-[20px] rounded-[12px] mb-6 border border-[#e2e8f0] flex flex-col gap-3">
      <div className="flex flex-wrap lg:flex-nowrap justify-between items-center gap-3">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <Tooltip title="Quay lại danh sách">
            <Button
              type="text"
              icon={<ArrowLeftOutlined />}
              onClick={onBack}
              className="shrink-0 text-[#6b7280] hover:text-[#1890ff] hover:bg-[#eff6ff]"
            />
          </Tooltip>
          <div className="flex items-center gap-2.5 flex-wrap min-w-0">
            <Input
              value={localName}
              onChange={(e) => setLocalName(e.target.value)}
              onBlur={handleBlur}
              onKeyDown={handleKeyDown}
              style={{
                width: `${Math.min(Math.max((localName || "").length + 3, 16), 34)}ch`,
              }}
              className="font-bold text-[#1f2937] text-[18px] border-none shadow-none bg-transparent hover:bg-slate-100 focus:bg-white px-2 py-0.5 rounded-md"
              placeholder="Tên đề cương mẫu..."
            />
            {version && (
              <span className="px-2 py-0.5 rounded-md bg-[#eff6ff] text-[#1890ff] text-[12px] font-semibold">
                {String(version).toLowerCase().startsWith("v")
                  ? version
                  : `v${version}`}
              </span>
            )}
            <SyncStatusTag status={syncStatus} />
            {isPublished ? (
              <Tooltip
                title={
                  publishedAt
                    ? `Ban hành lúc ${new Date(publishedAt).toLocaleString("vi-VN")}`
                    : "Đề cương mẫu đã được ban hành"
                }
              >
                <span>
                  <StatusTag status="published" />
                </span>
              </Tooltip>
            ) : (
              <StatusTag status="draft" />
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          <Button
            icon={<EyeOutlined />}
            onClick={onOpenDocxPreview}
            loading={actionLoading}
            className="h-9 px-4 rounded-[8px] font-medium border-[#e2e8f0] text-[#1f2937]"
          >
            Xem trước DOCX
          </Button>

          <Tooltip title={getSaveTooltipTitle()}>
            <Button
              icon={<SaveOutlined />}
              onClick={onSaveManual}
              loading={actionLoading}
              disabled={!canSave || actionLoading}
              className={
                canSave
                  ? "h-9 px-4 rounded-[8px] font-medium bg-[#eff6ff] text-[#1890ff] border-[#93c5fd] hover:bg-[#1890ff] hover:text-white"
                  : "h-9 px-4 rounded-[8px] font-medium"
              }
            >
              {isPublished ? "Lưu thay đổi" : "Lưu bản nháp"}
            </Button>
          </Tooltip>

          {!isPublished && (
            <Tooltip title="Ban hành đề cương mẫu cho toàn bộ hệ thống">
              <Button
                type="primary"
                icon={<SendOutlined />}
                loading={actionLoading}
                className="h-9 px-4 rounded-[8px] font-medium"
                onClick={() => {
                  Modal.confirm({
                    title: (
                      <span className="flex items-center gap-2 text-amber-600 font-bold">
                        <WarningOutlined /> Xác nhận Ban hành Đề cương mẫu
                      </span>
                    ),
                    content: (
                      <div className="space-y-2 mt-2 text-sm text-gray-600">
                        <p>
                          Bạn chuẩn bị ban hành mẫu{" "}
                          <strong className="text-gray-900">
                            {templateName || "Đề cương mẫu"}
                            {version ? ` (${version})` : ""}
                          </strong>
                          .
                        </p>
                        <p className="text-amber-700 bg-amber-50 p-2.5 rounded border border-amber-200">
                          {publishSyllabusesCount > 0 ? (
                            <>
                              Hành động này sẽ nhân bản tạo mới{" "}
                              <strong>{publishSyllabusesCount} đề cương</strong>{" "}
                              từ mẫu gốc, gửi thông báo tới các giảng viên liên
                              quan và không thể hoàn tác!
                            </>
                          ) : (
                            "Hành động này sẽ ban hành mẫu đề cương chính thức (không có đề cương nào được nhân bản thêm) và không thể hoàn tác!"
                          )}
                        </p>
                      </div>
                    ),
                    okText: "Đồng ý ban hành",
                    cancelText: "Hủy",
                    onOk: onPublish,
                  });
                }}
              >
                Ban hành (Publish)
              </Button>
            </Tooltip>
          )}
        </div>
      </div>

      <div className="pt-3 border-t border-[#f1f5f9] flex flex-wrap justify-between items-center gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            icon={<PlusOutlined />}
            onClick={onOpenAddMainModal}
            className="h-8 px-3.5 rounded-[8px] font-medium bg-[#eff6ff] text-[#1890ff] border-[#93c5fd] hover:bg-[#1890ff] hover:text-white"
          >
            Thêm Phần lớn
          </Button>

          <Button
            icon={<FileWordOutlined />}
            onClick={onOpenHeaderFooterModal}
            className="h-8 px-3.5 rounded-[8px] font-medium bg-[#f1f5f9] text-[#374151] border-transparent hover:border-[#cbd5e1]"
          >
            Header &amp; Footer
          </Button>

          <Button
            icon={<FormatPainterOutlined />}
            onClick={onOpenBulkSpacingModal}
            className="h-8 px-3.5 rounded-[8px] font-medium bg-[#f1f5f9] text-[#374151] border-transparent hover:border-[#cbd5e1]"
          >
            Định dạng hàng loạt
          </Button>

          <Tooltip
            title={
              canRollback
                ? "Hoàn tác thao tác định dạng hàng loạt gần nhất"
                : "Chưa có thao tác định dạng hàng loạt để hoàn tác"
            }
          >
            <Button
              danger={canRollback}
              icon={<UndoOutlined />}
              onClick={onRollbackBulkSpacing}
              disabled={!canRollback || actionLoading}
              className="h-8 px-3.5 rounded-[8px] font-medium"
            >
              {undoCount > 0 ? `Hoàn tác định dạng (${undoCount})` : "Hoàn tác định dạng"}
            </Button>
          </Tooltip>
        </div>

        <Tooltip title="Tải lại dữ liệu">
          <Button
            icon={<ReloadOutlined />}
            onClick={onReload}
            disabled={actionLoading}
            className="h-8 rounded-[8px]"
          >
            Tải lại
          </Button>
        </Tooltip>
      </div>
    </div>
  );
};

export default TemplateStudioHeader;
