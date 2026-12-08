import React, { useState, useEffect, useCallback, useMemo } from "react";
import { useParams, useNavigate, useSearchParams } from "react-router-dom";
import { Modal, message, Spin, Empty } from "antd";
import {
  DndContext,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";

import { authApis, endpoints, springApi } from "../../config/Apis";
import TemplateStyleService from "../../services/templateStyleService";
import BlockService from "../../services/blockService";
import CustomColumnService from "../../services/customColumnService";

import BlockFormatDrawer from "../../components/block_styler/BlockFormatDrawer";
import MainSectionFormatDrawer from "../../components/block_styler/MainSectionFormatDrawer";
import HeaderFooterEditor from "../../components/header_footer/HeaderFooterEditor";
import BulkSpacingModal from "../../components/block_styler/BulkSpacingModal";

import DocxPreviewModal from "./template_builder/DocxPreviewModal";
import AddMainSectionModal from "./template_builder/AddMainSectionModal";
import CustomSubSectionModal from "./template_builder/CustomSubSectionModal";
import SortableMainSectionCard from "./template_builder/SortableMainSectionCard";
import TemplateStudioHeader from "./template_builder/TemplateStudioHeader";
import { DEFAULT_BLOCK_LAYOUT } from "./template_builder/constants";
import useTemplateSections from "./template_builder/hooks/useTemplateSections";
import useTemplateDocxPreview from "./template_builder/hooks/useTemplateDocxPreview";

/**
 * Chuẩn hóa thông tin tiểu mục thành đối tượng phẳng để tạo snapshot so sánh thay đổi.
 */
const normalizeSubForSnapshot = (sub) => ({
  id: sub?.id ?? null,
  name: sub?.name || "",
  type: sub?.type || "",
  code: sub?.code || "",
  position: sub?.position ?? null,
  display_mode: sub?.display_mode ?? null,
  place_holder: sub?.place_holder ?? null,
  table_schema: sub?.table_schema ?? null,
  attribute_group_id: sub?.attribute_group_id ?? null,
});

// [Kỹ thuật: Snapshot Dirty-State Tracking với useMemo]
// Chuẩn hóa state biểu mẫu thành chuỗi JSON xác định (snapshot) để so sánh
// với bản đã lưu (savedSnapshot). Kết hợp useMemo giúp chỉ tính lại khi
// templateMeta hoặc sections thay đổi, tránh gửi request PUT thừa lên server.
const buildTemplateSnapshot = (meta, sectionList) =>
  JSON.stringify({
    name: meta?.name || "",
    version: meta?.version || "",
    main_sections: (sectionList || []).map((sec) => ({
      id: sec?.id ?? null,
      name: sec?.name || "",
      code: sec?.code || "",
      position: sec?.position ?? null,
      sub_sections: (sec?.sub_sections || []).map(normalizeSubForSnapshot),
    })),
  });

/**
 * Màn hình Studio thiết kế cấu trúc, định dạng block, header/footer và ban hành đề cương mẫu.
 */
const TemplateBuilder = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [syncStatus, setSyncStatus] = useState("synced");
  const [savedSnapshot, setSavedSnapshot] = useState("");
  const [hasPendingTemplateNotify, setHasPendingTemplateNotify] = useState(false);

  const [templateMeta, setTemplateMeta] = useState({
    name: "",
    version: "",
    status: "Draft",
    is_active: false,
  });
  const [sections, setSections] = useState([]);
  const [blocks, setBlocks] = useState([]);
  const [customColumns, setCustomColumns] = useState([]);
  const [attributeGroups, setAttributeGroups] = useState([]);
  const [blockLayout, setBlockLayout] = useState(DEFAULT_BLOCK_LAYOUT);
  const [publishedAt, setPublishedAt] = useState(null);
  const [canRollback, setCanRollback] = useState(false);

  const [blockDrawerOpen, setBlockDrawerOpen] = useState(false);
  const [selectedBlock, setSelectedBlock] = useState(null);
  const [mainSectionDrawerOpen, setMainSectionDrawerOpen] = useState(false);
  const [selectedMainSection, setSelectedMainSection] = useState(null);

  const [headerFooterModalOpen, setHeaderFooterModalOpen] = useState(false);
  const [bulkSpacingModalOpen, setBulkSpacingModalOpen] = useState(false);
  const [addMainModalOpen, setAddMainModalOpen] = useState(false);
  const [addSubModalOpen, setAddSubModalOpen] = useState(false);
  const [activeSectionIdForSub, setActiveSectionIdForSub] = useState(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  );

  const loadData = useCallback(async () => {
    if (!id) return;
    try {
      setLoading(true);
      const [tplSettled, styleSettled, blocksSettled, colsSettled, attrSettled] =
        await Promise.allSettled([
          authApis().get(`${endpoints["templates"]}${id}/`),
          TemplateStyleService.getStyleConfig(id),
          BlockService.getBlocks(id),
          CustomColumnService.getCustomColumns(id),
          authApis().get(endpoints["attribute-groups"]),
        ]);

      if (tplSettled.status !== "fulfilled") {
        throw tplSettled.reason;
      }

      const tplRes = tplSettled.value;
      const styleData = styleSettled.status === "fulfilled" ? styleSettled.value : null;
      const blockList = blocksSettled.status === "fulfilled" ? blocksSettled.value : [];
      const colList = colsSettled.status === "fulfilled" ? colsSettled.value : [];
      const attrRes = attrSettled.status === "fulfilled" ? attrSettled.value : null;

      const loadedMeta = {
        name: tplRes.data?.name || "",
        version: tplRes.data?.version || "",
        status: tplRes.data?.status || "Draft",
        is_active: Boolean(tplRes.data?.is_active),
      };
      setTemplateMeta(loadedMeta);

      const rawSections = Array.isArray(tplRes.data?.main_sections) ? tplRes.data.main_sections : [];
      const sortedSections = [...rawSections].sort((a, b) => (a.position || 0) - (b.position || 0));
      setSections(sortedSections);
      setSavedSnapshot(buildTemplateSnapshot(loadedMeta, sortedSections));
      setHasPendingTemplateNotify(false);
      setSyncStatus("synced");

      if (styleData?.block_layout) {
        setBlockLayout({ ...DEFAULT_BLOCK_LAYOUT, ...styleData.block_layout });
      }

      const layout = styleData?.block_layout || tplRes.data?.block_layout || {};
      setCanRollback(Boolean(layout.bulk_spacing_backup));
      setPublishedAt(styleData?.layout_published_at || tplRes.data?.layout_published_at || null);
      const normalizedBlocks = Array.isArray(blockList)
        ? blockList
        : blockList?.results || [];
      setBlocks(normalizedBlocks);
      setCustomColumns(
        Array.isArray(colList) ? colList : colList?.results || [],
      );
      setAttributeGroups(attrRes?.data?.results || attrRes?.data || []);
    } catch (err) {
      console.error("Lỗi khi tải TemplateBuilder:", err);
      message.error("Lỗi khi tải dữ liệu đề cương mẫu.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (searchParams.get("openHeaderFooter") === "1") {
      setHeaderFooterModalOpen(true);
      searchParams.delete("openHeaderFooter");
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const blockMap = useMemo(() => {
    const map = {};
    (blocks || []).forEach((b) => {
      if (b.sub_section) map[`sub_${b.sub_section}`] = b;
      if (b.config?.code) map[b.config.code] = b;
      if (b.config?.table_code) map[b.config.table_code] = b;
      if (b.code) map[b.code] = b;
      if (b.name) map[b.name] = b;
    });
    return map;
  }, [blocks]);

  const currentSnapshot = useMemo(
    () => buildTemplateSnapshot(templateMeta, sections),
    [templateMeta, sections],
  );

  const hasStructureChanges = useMemo(
    () => Boolean(savedSnapshot) && currentSnapshot !== savedSnapshot,
    [currentSnapshot, savedSnapshot],
  );

  const hasUnsavedChanges = useMemo(
    () => hasStructureChanges || hasPendingTemplateNotify,
    [hasStructureChanges, hasPendingTemplateNotify],
  );

  const effectiveSyncStatus =
    syncStatus === "syncing" || syncStatus === "error"
      ? syncStatus
      : hasUnsavedChanges
        ? "unsaved"
        : "synced";

  const saveSectionsToServer = async (nextSections, customMeta = null) => {
    if (!id) return false;
    try {
      setSyncStatus("syncing");
      const meta = customMeta || templateMeta;
      const res = await authApis().put(`${endpoints["templates"]}${id}/`, {
        name: meta.name,
        version: meta.version,
        main_sections: nextSections,
      });

      let savedSections = nextSections;
      if (res?.data?.main_sections && Array.isArray(res.data.main_sections)) {
        savedSections = [...res.data.main_sections].sort(
          (a, b) => (a.position || 0) - (b.position || 0),
        );
        setSections(savedSections);
      }

      setSavedSnapshot(buildTemplateSnapshot(meta, savedSections));
      setSyncStatus("synced");

      const refreshedBlocks = await BlockService.getBlocks(id);
      if (Array.isArray(refreshedBlocks)) {
        setBlocks(refreshedBlocks);
      }
      return true;
    } catch (err) {
      console.error("Save template sections error:", err?.response?.data || err);
      setSyncStatus("error");
      const detail = err?.response?.data?.detail || err?.response?.data?.error;
      message.error(detail || "Lỗi khi lưu cấu trúc đề cương mẫu!");
      return false;
    }
  };

  const handleMarkDirty = () => {
    setSyncStatus("unsaved");
  };

  const {
    handleDragEnd,
    handleAddMainSection,
    handleRemoveMainSection,
    handleUpdateSectionName,
    handleAddSubSection,
    handleRemoveSubSection,
    handleUpdateSubName,
    handleUpdateTemplateName,
  } = useTemplateSections(sections, setSections, templateMeta, setTemplateMeta, handleMarkDirty);

  const {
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
  } = useTemplateDocxPreview(id, blocks, blockLayout, setActionLoading, sections);

  const selectedBlockCustomColumns = useMemo(() => {
    const tCode = selectedBlock?.config?.table_code || selectedBlock?.code?.toLowerCase();
    if (!tCode) return [];
    return (customColumns || []).filter((c) => c.table_code === tCode);
  }, [customColumns, selectedBlock]);

  const handleOpenSubStyleDrawer = async (block, sub) => {
    const existingBlock = (blocks || []).find(
      (b) =>
        b.id === block?.id ||
        (sub?.id && Number(b.sub_section) === Number(sub.id)) ||
        (sub?.code && (b.code === sub.code || b.config?.code === sub.code)),
    );

    if (existingBlock) {
      setSelectedBlock(existingBlock);
      setBlockDrawerOpen(true);
      return;
    }

    const isTempSub = typeof sub?.id !== "number";
    if (isTempSub) {
      message.warning(
        "Vui lòng bấm \"Lưu thay đổi\" để lưu tiểu mục mới trước khi định dạng.",
      );
      return;
    }

    try {
      setActionLoading(true);
      const refreshed = await BlockService.getBlocks(id);
      const freshList = Array.isArray(refreshed)
        ? refreshed
        : refreshed?.results || [];
      const foundAfterRefresh = freshList.find(
        (b) =>
          Number(b.sub_section) === Number(sub.id) ||
          (sub?.code && (b.code === sub.code || b.config?.code === sub.code)),
      );

      if (foundAfterRefresh) {
        setBlocks(freshList);
        setSelectedBlock(foundAfterRefresh);
        setBlockDrawerOpen(true);
        return;
      }

      const created = await BlockService.createBlock(id, {
        sub_section: sub.id,
        block_type: (sub.type || "text").toLowerCase(),
        code: sub.code || "",
        name: sub.name || "",
        config: {
          code: sub.code || "",
          table_code: sub.type === "reference" ? sub.code || "" : undefined,
        },
      });
      if (!created) {
        message.error("Không thể khởi tạo cấu hình định dạng cho tiểu mục này.");
        return;
      }
      setBlocks([...freshList, created]);
      setSelectedBlock(created);
      setBlockDrawerOpen(true);
    } catch (err) {
      console.error("Open sub style drawer error:", err);
      message.error("Không thể mở định dạng cho tiểu mục này.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleSaveBlockDrawer = async (updatedBlock) => {
    try {
      const result = await BlockService.batchSaveBlock(id, updatedBlock.id, {
        style_config: updatedBlock.style_config,
        config: updatedBlock.config,
        label_overrides: updatedBlock.label_overrides,
        new_custom_columns: updatedBlock.new_custom_columns || [],
        updated_custom_columns: updatedBlock.updated_custom_columns || [],
      });

      const savedBlock = result?.block || updatedBlock;
      setBlocks((prev) => prev.map((b) => (b.id === updatedBlock.id ? savedBlock : b)));
      setSelectedBlock(savedBlock);

      if (result?.block_layout) {
        setBlockLayout(result.block_layout);
      }

      const created = result?.created_custom_columns || [];
      const updated = result?.updated_custom_columns || [];
      if (created.length > 0 || updated.length > 0) {
        setCustomColumns((prev) => {
          let next = [...prev];
          updated.forEach((u) => {
            next = next.map((c) => (c.id === u.id ? u : c));
          });
          return [...next, ...created];
        });
      }

      setHasPendingTemplateNotify(true);
      setSyncStatus("unsaved");
      message.success("Đã lưu định dạng block thành công!");
      setBlockDrawerOpen(false);
    } catch {
      message.error("Lỗi khi lưu định dạng block.");
    }
  };

  const handleCreateCustomColumn = async (colData) => {
    const res = await CustomColumnService.createCustomColumn(id, colData);
    setCustomColumns((prev) => [...prev, res]);
    message.success("Thêm cột tùy biến thành công!");
    return res;
  };

  const handleDeleteCustomColumn = (colId) => {
    setCustomColumns((prev) => prev.filter((c) => c.id !== colId));
  };

  const handleOpenSectionStyleDrawer = (sec) => {
    setSelectedMainSection(sec);
    setMainSectionDrawerOpen(true);
  };

  const handleSaveMainSectionStyle = async (styleConfig) => {
    if (!selectedMainSection) return;
    try {
      const msId = selectedMainSection.id;
      const res = await TemplateStyleService.updateMainSectionStyle(id, msId, styleConfig);
      const savedConfig = res?.style_config || styleConfig;

      setBlockLayout((prev) => {
        const nextMainStyles = {
          ...(prev?.main_sections_style || {}),
          [String(msId)]: savedConfig,
        };
        if (selectedMainSection.code) {
          nextMainStyles[String(selectedMainSection.code)] = savedConfig;
        }
        return {
          ...prev,
          main_sections_style: nextMainStyles,
        };
      });
      setHasPendingTemplateNotify(true);
      setSyncStatus("unsaved");
      message.success("Đã lưu định dạng Phần lớn.");
      setMainSectionDrawerOpen(false);
    } catch (err) {
      console.error("Save main section style error:", err);
      message.error("Lỗi khi lưu định dạng Phần lớn.");
    }
  };

  const handleHeaderFooterUpdated = (hfData) => {
    setBlockLayout((prev) => ({ ...prev, header_footer: hfData }));
    setHasPendingTemplateNotify(true);
    setSyncStatus("unsaved");
  };

  const handleBulkSpacingApplied = async (result) => {
    setCanRollback(Boolean(result?.can_rollback));
    await loadData();
    setHasPendingTemplateNotify(true);
    setSyncStatus("unsaved");
  };

  const handleRollbackBulkSpacing = async () => {
    try {
      const res = await BlockService.rollbackBulkSpacing(id);
      message.success(`Đã hoàn tác định dạng cho ${res?.restored_count ?? 0} tiểu mục.`);
      setCanRollback(false);
      await loadData();
      setHasPendingTemplateNotify(true);
      setSyncStatus("unsaved");
    } catch {
      message.error("Hoàn tác định dạng thất bại.");
    }
  };

  const handlePublish = async () => {
    if (!sections || sections.length === 0) {
      return message.error(
        "Template chưa có phần lớn (MainSection) nào. Không thể ban hành!",
      );
    }
    try {
      setActionLoading(true);
      const res = await TemplateStyleService.publishStyle(id, blockLayout);
      let cloneSuccess = false;
      try {
        await springApi().post(endpoints["publish-template"](id));
        cloneSuccess = true;
      } catch (springErr) {
        const errorMsg = springErr?.response?.data || springErr.message;
        message.warning(`Đã ban hành cấu hình mẫu, nhưng nhân bản đề cương thất bại: ${errorMsg}`);
      }
      setPublishedAt(res.layout_published_at || new Date().toISOString());
      setTemplateMeta((prev) => ({ ...prev, is_active: true, status: "Published" }));
      if (cloneSuccess) {
        message.success("Ban hành đề cương mẫu và nhân bản toàn bộ đề cương thành công!");
      }
    } catch {
      message.error("Lỗi khi ban hành đề cương mẫu.");
    } finally {
      setActionLoading(false);
    }
  };

  const isPublished = Boolean(
    templateMeta.status === "Published" || templateMeta.is_active || publishedAt,
  );

  const handleSaveManual = async () => {
    if (!hasUnsavedChanges && syncStatus !== "error") {
      message.info("Không có thay đổi nào cần lưu.");
      return;
    }
    try {
      setActionLoading(true);
      if (hasStructureChanges) {
        const saved = await saveSectionsToServer(sections);
        if (!saved) return;
      }
      if (id && blockLayout) {
        await TemplateStyleService.saveDraftStyle(id, blockLayout, {
          notify: isPublished,
          sync_syllabuses: isPublished && !hasStructureChanges,
        });
      }
      setHasPendingTemplateNotify(false);
      setSyncStatus("synced");
      message.success(
        isPublished
          ? "Đã lưu và gửi thông báo cập nhật đề cương thành công!"
          : "Đã lưu bản nháp đề cương mẫu thành công!",
      );
    } catch {
      setSyncStatus("error");
      message.error("Lỗi khi lưu thay đổi đề cương mẫu.");
    } finally {
      setActionLoading(false);
    }
  };

  const currentMainSectionStyle = useMemo(() => {
    if (!selectedMainSection) return {};
    const styles = blockLayout?.main_sections_style || {};
    return (
      styles[String(selectedMainSection.id)] ||
      styles[String(selectedMainSection.code)] ||
      {}
    );
  }, [blockLayout?.main_sections_style, selectedMainSection]);

  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-screen">
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div className="w-full pb-10">
      <TemplateStudioHeader
        templateName={templateMeta.name}
        version={templateMeta.version}
        publishedAt={publishedAt}
        isPublished={isPublished}
        syncStatus={effectiveSyncStatus}
        hasUnsavedChanges={hasUnsavedChanges}
        actionLoading={actionLoading}
        canRollback={canRollback}
        onBack={() => navigate("/specialist/templates")}
        onReload={loadData}
        onSaveManual={handleSaveManual}
        onUpdateTemplateName={handleUpdateTemplateName}
        onOpenAddMainModal={() => setAddMainModalOpen(true)}
        onOpenHeaderFooterModal={() => setHeaderFooterModalOpen(true)}
        onOpenBulkSpacingModal={() => setBulkSpacingModalOpen(true)}
        onRollbackBulkSpacing={handleRollbackBulkSpacing}
        onOpenDocxPreview={handleOpenDocxPreviewModal}
        onPublish={handlePublish}
      />

      <div className="flex flex-col xl:flex-row gap-6 w-full">
        <div className="flex-1 min-w-0 w-full">
          <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
            <SortableContext items={sections.map((s) => s.id)} strategy={verticalListSortingStrategy}>
              {sections.length === 0 ? (
                <Empty description="Chưa có phần lớn nào. Hãy thêm phần lớn đầu tiên!" />
              ) : (
                sections.map((section, index) => (
                  <SortableMainSectionCard
                    key={section.id}
                    index={index}
                    section={section}
                    sectionStyle={
                      blockLayout?.main_sections_style?.[String(section.id)] ||
                      blockLayout?.main_sections_style?.[String(section.code)] ||
                      {}
                    }
                    blockMap={blockMap}
                    activeSubId={blockDrawerOpen ? selectedBlock?.sub_section : null}
                    onUpdateSectionName={handleUpdateSectionName}
                    onRemoveSection={handleRemoveMainSection}
                    onOpenSectionStyleDrawer={handleOpenSectionStyleDrawer}
                    onOpenAddSubModal={(secId) => {
                      setActiveSectionIdForSub(secId);
                      setAddSubModalOpen(true);
                    }}
                    onUpdateSubName={handleUpdateSubName}
                    onOpenSubStyleDrawer={handleOpenSubStyleDrawer}
                    onRemoveSub={handleRemoveSubSection}
                  />
                ))
              )}
            </SortableContext>
          </DndContext>
        </div>

        {blockDrawerOpen && selectedBlock && (
          <div className="w-full xl:w-[680px] 2xl:w-[740px] shrink-0 xl:sticky xl:top-[88px] self-start">
            <BlockFormatDrawer
              inline
              open={blockDrawerOpen}
              onClose={() => setBlockDrawerOpen(false)}
              block={selectedBlock}
              templateId={id}
              blockLayout={blockLayout}
              customColumns={selectedBlockCustomColumns}
              onCreateCustomColumn={handleCreateCustomColumn}
              onDeleteCustomColumn={handleDeleteCustomColumn}
              onSave={handleSaveBlockDrawer}
              onPreview={handlePreviewFromDrawer}
            />
          </div>
        )}
      </div>

      <MainSectionFormatDrawer
        open={mainSectionDrawerOpen}
        onClose={() => setMainSectionDrawerOpen(false)}
        mainSection={selectedMainSection}
        styleConfig={currentMainSectionStyle}
        fallbackStyle={blockLayout?.named_styles?.SYLLABUS_HEADING_1}
        onSave={handleSaveMainSectionStyle}
        onPreview={(draft) => handlePreviewFromMainDrawer(draft, selectedMainSection)}
      />

      <Modal
        title={null}
        closable={false}
        open={headerFooterModalOpen}
        onCancel={() => setHeaderFooterModalOpen(false)}
        footer={null}
        width={1320}
        style={{ top: 16 }}
        styles={{ body: { padding: 0, borderRadius: "12px", overflow: "hidden" } }}
        destroyOnHidden
      >
        <HeaderFooterEditor
          templateId={id}
          onClose={() => setHeaderFooterModalOpen(false)}
          onUpdated={handleHeaderFooterUpdated}
        />
      </Modal>

      <BulkSpacingModal
        open={bulkSpacingModalOpen}
        templateId={id}
        mainSections={sections}
        blocks={blocks}
        onApplied={handleBulkSpacingApplied}
        onClose={() => setBulkSpacingModalOpen(false)}
      />

      <DocxPreviewModal
        open={docxPreviewModalOpen}
        onClose={() => setDocxPreviewModalOpen(false)}
        templateName={templateMeta?.name}
        templateVersion={templateMeta?.version}
        previewUrl={previewUrl}
        hasRendered={hasDocxRendered}
        actionLoading={actionLoading}
        onRenderDocx={handlePreviewDocx}
        onDownloadDocx={handleDownloadDocx}
        docxContainerRef={docxContainerRef}
      />

      <AddMainSectionModal
        open={addMainModalOpen}
        onClose={() => setAddMainModalOpen(false)}
        onAddSection={handleAddMainSection}
        nextPosition={sections.length + 1}
      />

      <CustomSubSectionModal
        isOpen={addSubModalOpen}
        onClose={() => setAddSubModalOpen(false)}
        onAdd={handleAddSubSection}
        attributeGroups={attributeGroups}
        sectionId={activeSectionIdForSub}
        currentLength={
          sections.find((s) => s.id === activeSectionIdForSub)?.sub_sections?.length || 0
        }
      />
    </div>
  );
};

export default TemplateBuilder;
