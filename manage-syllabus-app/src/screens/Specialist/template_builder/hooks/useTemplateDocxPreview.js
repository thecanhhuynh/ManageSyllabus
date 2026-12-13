import { useState, useRef } from "react";
import { message } from "antd";
import TemplateStyleService from "../../../../services/templateStyleService";
import { getApiErrorMessage } from "../../../../utils/apiMessage";

const syncRenderedPageNumbers = (container) => {
  if (!container) return;
  const pages = container.querySelectorAll("section.docx-preview");
  const totalPages = pages.length;
  if (totalPages === 0) return;

  pages.forEach((sec, idx) => {
    const footer = sec.querySelector("footer");
    if (!footer) return;
    const walker = document.createTreeWalker(footer, NodeFilter.SHOW_TEXT);
    const textNodes = [];
    let current = walker.nextNode();
    while (current) {
      if (current.nodeValue && current.nodeValue.trim()) {
        textNodes.push(current);
      }
      current = walker.nextNode();
    }
    const pageNumText = String(idx + 1);
    const totalText = String(totalPages);
    const slashIdx = textNodes.findIndex((n) => n.nodeValue.includes("/"));
    if (slashIdx > 0 && textNodes[slashIdx - 1]) {
      textNodes[slashIdx - 1].nodeValue = pageNumText;
    }
    if (slashIdx >= 0 && textNodes[slashIdx + 1]) {
      textNodes[slashIdx + 1].nodeValue = totalText;
    }
  });
};

/**
 * Chuẩn hóa danh sách sections hiện tại trên UI thành payload preview_sections để xem trước DOCX ngay cả khi chưa lưu.
 */
const buildPreviewSectionsPayload = (sections) => {
  if (!Array.isArray(sections)) return undefined;
  return sections.map((sec, idx) => ({
    id: sec?.id ?? null,
    code: sec?.code || "",
    name: sec?.name || "",
    position: sec?.position ?? idx + 1,
    sub_sections: (sec?.sub_sections || []).map((sub, subIdx) => ({
      id: sub?.id ?? null,
      code: sub?.code || "",
      name: sub?.name || "",
      type: sub?.type || "text",
      position: sub?.position ?? subIdx + 1,
    })),
  }));
};

export const useTemplateDocxPreview = (
  id,
  blocks,
  blockLayout,
  setActionLoading,
  sections = null,
) => {
  const [previewUrl, setPreviewUrl] = useState(null);
  const [hasDocxRendered, setHasDocxRendered] = useState(false);
  const [docxPreviewModalOpen, setDocxPreviewModalOpen] = useState(false);
  const docxContainerRef = useRef(null);

  const handlePreviewDocx = async (overrides = {}) => {
    try {
      setActionLoading(true);
      const baseBlockStyles = (blocks || []).reduce((acc, b) => {
        if (b?.code) acc[b.code] = b.style_config || {};
        return acc;
      }, {});
      const mergedBlockStyles = { ...baseBlockStyles, ...(overrides?.block_styles || {}) };

      const baseBlockConfigs = (blocks || []).reduce((acc, b) => {
        if (b?.code) acc[b.code] = b.config || {};
        return acc;
      }, {});
      const mergedBlockConfigs = { ...baseBlockConfigs, ...(overrides?.block_configs || {}) };

      const previewSections = buildPreviewSectionsPayload(sections);
      const payloadLayout = {
        ...blockLayout,
        ...(overrides?.block_layout || {}),
        block_styles: mergedBlockStyles,
        block_configs: mergedBlockConfigs,
        ...(previewSections !== undefined ? { preview_sections: previewSections } : {}),
      };

      const res = await TemplateStyleService.previewStyle(id, payloadLayout);
      if (!res?.preview_url) {
        message.warning("Không nhận được URL file xem trước!");
        return;
      }
      setPreviewUrl(res.preview_url);

      const response = await fetch(res.preview_url, { cache: "no-store" });
      if (!response.ok) throw new Error("Không thể tải file xem trước.");
      const blob = await response.blob();

      const { renderAsync } = await import("docx-preview");
      let container = docxContainerRef.current;
      for (let i = 0; i < 10 && !container; i++) {
        await new Promise((r) => setTimeout(r, 60));
        container = docxContainerRef.current;
      }

      if (container) {
        container.innerHTML = "";
        await renderAsync(blob, container, null, {
          className: "docx-preview",
          inWrapper: true,
          ignoreWidth: false,
          ignoreHeight: false,
          renderHeaders: true,
          renderFooters: true,
        });
        syncRenderedPageNumbers(container);
        setHasDocxRendered(true);
      }
      message.success("Render xem trước DOCX thành công!");
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi khi render bản xem trước DOCX."));
    } finally {
      setActionLoading(false);
    }
  };

  const handleOpenDocxPreviewModal = async () => {
    setDocxPreviewModalOpen(true);
    await handlePreviewDocx();
  };

  const handlePreviewFromDrawer = async (draftBlockStyle, draftBlockConfig) => {
    if (!draftBlockStyle && !draftBlockConfig) return;
    setDocxPreviewModalOpen(true);
    await handlePreviewDocx({
      block_styles: draftBlockStyle,
      block_configs: draftBlockConfig,
    });
  };

  const handlePreviewFromMainDrawer = async (draftMainStyle, selectedMainSection) => {
    if (!draftMainStyle || !selectedMainSection) return;
    setDocxPreviewModalOpen(true);
    await handlePreviewDocx({
      block_layout: {
        main_sections_style: {
          ...(blockLayout?.main_sections_style || {}),
          [String(selectedMainSection.id)]: draftMainStyle,
        },
      },
    });
  };

  const handleDownloadDocx = () => {
    if (!previewUrl) return;
    const link = document.createElement("a");
    link.href = previewUrl;
    link.download = `preview_template_${id || "docx"}.docx`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return {
    previewUrl,
    hasDocxRendered,
    docxPreviewModalOpen,
    setDocxPreviewModalOpen,
    docxContainerRef,
    handlePreviewDocx,
    handleOpenDocxPreviewModal,
    handlePreviewFromDrawer,
    handlePreviewFromMainDrawer,
    handleDownloadDocx,
  };
};

export default useTemplateDocxPreview;
