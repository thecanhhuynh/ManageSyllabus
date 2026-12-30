import { message } from "antd";
import { authApis, endpoints } from "../config/Apis";
import { extractBlobErrorMessage } from "./apiMessage";

const EXPORT_FILE_CONFIG = {
  docx: {
    endpointKey: "export-docx",
    mime: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ext: "docx",
    label: "Word",
    timeout: 30000,
  },
  pdf: {
    endpointKey: "export-pdf",
    mime: "application/pdf",
    ext: "pdf",
    label: "PDF",
    timeout: 45000,
  },
};

export const exportSyllabusFile = async ({
  syllabusId,
  fileType = "docx",
  onStart,
  onFinish,
}) => {
  const cfg = EXPORT_FILE_CONFIG[fileType] || EXPORT_FILE_CONFIG.docx;
  const toastKey = `export_${syllabusId}_${cfg.ext}`;

  try {
    if (onStart) onStart();
    message.loading({
      content: `Đang tạo tệp ${cfg.label}...`,
      key: toastKey,
    });

    const url = endpoints[cfg.endpointKey](syllabusId);
    const res = await authApis().get(url, {
      responseType: "blob",
      timeout: cfg.timeout,
    });

    const fileData = res?.data ?? res;
    if (!fileData) {
      throw new Error("Không nhận được dữ liệu tệp từ máy chủ.");
    }

    const blob = new Blob([fileData], { type: cfg.mime });
    const downloadUrl = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.setAttribute("download", `De_Cuong_${syllabusId}.${cfg.ext}`);
    document.body.appendChild(link);
    link.click();
    link.parentNode.removeChild(link);
    window.URL.revokeObjectURL(downloadUrl);

    message.success({
      content: `Đã tải tệp ${cfg.label} thành công!`,
      key: toastKey,
    });
  } catch (err) {
    console.error(err);
    const errMsg = await extractBlobErrorMessage(
      err,
      `Lỗi khi xuất tệp ${cfg.label}!`,
    );
    message.error({
      content: errMsg,
      key: toastKey,
    });
  } finally {
    if (onFinish) onFinish();
  }
};
