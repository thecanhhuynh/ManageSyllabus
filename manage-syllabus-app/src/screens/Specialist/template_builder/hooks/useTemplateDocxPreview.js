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

const resolvePreviewError = async (err) => {
  const data = err?.response?.data;
  if (data instanceof Blob && typeof data.text === "function") {
    try {
      const text = await data.text();
      const parsed = JSON.parse(text);
      return getApiErrorMessage(
        { response: { data: parsed } },
        "Lỗi khi tạo bản xem trước tài liệu.",
      );
    } catch {
      return "Lỗi khi tạo bản xem trước tài liệu.";
    }
  }
  return getApiErrorMessage(err, "Lỗi khi tạo bản xem trước tài liệu.");
};

export const useTemplateDocxPreview = (
  id,
  blocks,
  blockLayout,
  setActionLoading,
  sections = null,
  customColumns = null,
) => {
  const [previewBlob, setPreviewBlob] = useState(null);
  const [hasDocxRendered, setHasDocxRendered] = useState(false);
  const [docxPreviewModalOpen, setDocxPreviewModalOpen] = useState(false);
  const docxContainerRef = useRef(null);
  const lastRenderedSigRef = useRef(null);

  const fetchDocxBlob = async (payloadLayout) => {
    const raw = await TemplateStyleService.previewStyle(id, payloadLayout);
    const blob = raw instanceof Blob ? raw : null;
    if (!blob || blob.size === 0) {
      message.warning("Không nhận được dữ liệu tệp xem trước!");
      return null;
    }
    return blob;
  };

  const handlePreviewDocx = async (overrides = {}) => {
    const { force = false, ...layoutOverrides } = overrides || {};
    const payloadLayout = buildPayloadLayout(blocks, blockLayout, sections, layoutOverrides);
    const signature = JSON.stringify({ id, payloadLayout, customColumns });
    const hasRenderedDom = Boolean(docxContainerRef.current?.childElementCount);

    if (!force && hasDocxRendered && hasRenderedDom && lastRenderedSigRef.current === signature) {
      return;
    }

    const cachedBlob = !force ? DOCX_BLOB_CACHE.get(signature) : null;
    try {
      setActionLoading(true);
      const blob = cachedBlob || (await fetchDocxBlob(payloadLayout));
      if (!blob) return;
      setPreviewBlob(blob);
      if (!cachedBlob) DOCX_BLOB_CACHE.set(signature, blob);

      const rendered = await renderDocxBlob(blob, docxContainerRef);
      if (rendered) {
        lastRenderedSigRef.current = signature;
        setHasDocxRendered(true);
      }
      if (!cachedBlob) message.success("Tạo bản xem trước tài liệu thành công!");
    } catch (err) {
      message.error(await resolvePreviewError(err));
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
    if (!previewBlob) return;
    const objectUrl = window.URL.createObjectURL(previewBlob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = `preview_template_${id || "docx"}.docx`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.URL.revokeObjectURL(objectUrl);
  };

  return {
    previewUrl: previewBlob ? "ready" : null,
    previewBlob,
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
