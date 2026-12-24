import { useState, useRef } from "react";
import { message } from "antd";
import TemplateStyleService from "../../../../services/templateStyleService";
import { getApiErrorMessage } from "../../../../utils/apiMessage";
import { createLruCache } from "../../../../utils/lruCache";

const DOCX_BLOB_CACHE = createLruCache(5);

export const clearDocxPreviewCache = () => {
  DOCX_BLOB_CACHE.clear();
};

const waitForContainer = async (containerRef) => {
  for (let i = 0; i < 10; i++) {
    if (containerRef.current) return containerRef.current;
    await new Promise((resolve) => setTimeout(resolve, 60));
  }
  return containerRef.current;
};

const renderDocxBlob = async (blob, containerRef) => {
  const { renderAsync } = await import("docx-preview");
  const container = await waitForContainer(containerRef);
  if (!container) return false;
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
  return true;
};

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

const buildPayloadLayout = (blocks, blockLayout, sections, layoutOverrides = {}) => {
  const baseBlockStyles = (blocks || []).reduce((acc, b) => {
    if (b?.code) acc[b.code] = b.style_config || {};
    return acc;
  }, {});
  const mergedBlockStyles = { ...baseBlockStyles, ...(layoutOverrides?.block_styles || {}) };

  const baseBlockConfigs = (blocks || []).reduce((acc, b) => {
    if (b?.code) acc[b.code] = b.config || {};
    return acc;
  }, {});
  const mergedBlockConfigs = { ...baseBlockConfigs, ...(layoutOverrides?.block_configs || {}) };

  const previewSections = buildPreviewSectionsPayload(sections);
  return {
    ...blockLayout,
    ...(layoutOverrides?.block_layout || {}),
    block_styles: mergedBlockStyles,
    block_configs: mergedBlockConfigs,
    ...(previewSections !== undefined ? { preview_sections: previewSections } : {}),
  };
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
  const lastRenderedSigRef = useRef(null);

  const fetchDocxEntry = async (payloadLayout) => {
    const res = await TemplateStyleService.previewStyle(id, payloadLayout);
    if (!res?.preview_url) {
      message.warning("Không nhận được đường dẫn tệp xem trước!");
      return null;
    }
    const response = await fetch(res.preview_url, { cache: "no-store" });
    if (!response.ok) throw new Error("Không thể tải tệp xem trước.");
    const blob = await response.blob();
    return { previewUrl: res.preview_url, blob };
  };

  const handlePreviewDocx = async (overrides = {}) => {
    const { force = false, ...layoutOverrides } = overrides || {};
    const payloadLayout = buildPayloadLayout(blocks, blockLayout, sections, layoutOverrides);
    const signature = JSON.stringify({ id, payloadLayout });
    const hasRenderedDom = Boolean(docxContainerRef.current?.childElementCount);

    if (!force && hasDocxRendered && hasRenderedDom && lastRenderedSigRef.current === signature) {
      return;
    }

    const cachedEntry = !force ? DOCX_BLOB_CACHE.get(signature) : null;
    try {
      setActionLoading(true);
      const entry = cachedEntry || (await fetchDocxEntry(payloadLayout));
      if (!entry) return;
      setPreviewUrl(entry.previewUrl);
      if (!cachedEntry) DOCX_BLOB_CACHE.set(signature, entry);

      const rendered = await renderDocxBlob(entry.blob, docxContainerRef);
      if (rendered) {
        lastRenderedSigRef.current = signature;
        setHasDocxRendered(true);
      }
      if (!cachedEntry) message.success("Tạo bản xem trước tài liệu thành công!");
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi khi tạo bản xem trước tài liệu."));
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
