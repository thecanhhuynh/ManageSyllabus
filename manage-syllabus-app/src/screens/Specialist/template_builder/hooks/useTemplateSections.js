import { arrayMove } from "@dnd-kit/sortable";
import { message } from "antd";

/**
 * Hook quản lý danh sách mục lớn/tiểu mục trong Template Builder (kéo thả, đổi tên, thêm/xóa có bảo vệ block hệ thống).
 */
export const useTemplateSections = (
  sections,
  setSections,
  templateMeta,
  setTemplateMeta,
  onMarkDirty,
) => {
  const markDirty = () => {
    if (typeof onMarkDirty === "function") {
      onMarkDirty();
    }
  };

  const handleMainDragEnd = (activeId, overId) => {
    const oldIndex = sections.findIndex((s) => s.id === activeId);
    const newIndex = sections.findIndex((s) => s.id === overId);
    if (oldIndex < 0 || newIndex < 0) return;

    const reordered = arrayMove(sections, oldIndex, newIndex).map((s, idx) => ({
      ...s,
      position: idx + 1,
    }));
    setSections(reordered);
    markDirty();
  };

  const handleSubDragEnd = (activeId, overId) => {
    const section = sections.find((s) =>
      (s.sub_sections || []).some((sub) => sub.id === activeId),
    );
    if (!section) return;

    const oldIndex = section.sub_sections.findIndex((s) => s.id === activeId);
    const newIndex = section.sub_sections.findIndex((s) => s.id === overId);
    if (oldIndex < 0 || newIndex < 0) return;

    const reorderedSubs = arrayMove(section.sub_sections, oldIndex, newIndex).map(
      (sub, idx) => ({ ...sub, position: idx + 1 }),
    );
    const updatedSections = sections.map((s) =>
      s.id === section.id ? { ...s, sub_sections: reorderedSubs } : s,
    );
    setSections(updatedSections);
    markDirty();
  };

  const handleDragEnd = (event) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;

    const isMain = sections.some((s) => s.id === active.id);
    if (isMain) {
      handleMainDragEnd(active.id, over.id);
      return;
    }
    handleSubDragEnd(active.id, over.id);
  };

  const handleAddMainSection = (newSection) => {
    const nextSections = [...sections, newSection];
    setSections(nextSections);
    markDirty();
    message.success(`Đã thêm Phần lớn: ${newSection.name}`);
  };

  const PROTECTED_SYSTEM_CODES = new Set(["subject_name_vi", "subject_code"]);

  const isProtectedSub = (sub) => {
    if (!sub) return false;
    if (String(sub.type || "").toLowerCase() === "reference") return true;
    return PROTECTED_SYSTEM_CODES.has(String(sub.code || "").trim());
  };

  const handleRemoveMainSection = (sectionId) => {
    const target = sections.find((s) => s.id === sectionId);
    if ((target?.sub_sections || []).some(isProtectedSub)) {
      message.warning("Không thể xóa Phần lớn có chứa mục hệ thống.");
      return;
    }
    const nextSections = sections
      .filter((s) => s.id !== sectionId)
      .map((s, idx) => ({ ...s, position: idx + 1 }));
    setSections(nextSections);
    markDirty();
    message.success("Đã xóa Phần lớn.");
  };

  const handleUpdateSectionName = (sectionId, newName) => {
    const existing = sections.find((s) => s.id === sectionId);
    if (!existing || existing.name === newName) return;
    const nextSections = sections.map((s) =>
      s.id === sectionId ? { ...s, name: newName } : s,
    );
    setSections(nextSections);
    markDirty();
  };

  const handleAddSubSection = (sectionId, newSub) => {
    const nextSections = sections.map((sec) => {
      if (sec.id !== sectionId) return sec;
      return { ...sec, sub_sections: [...(sec.sub_sections || []), newSub] };
    });
    setSections(nextSections);
    markDirty();
    message.success(`Đã thêm mục con: ${newSub.name}`);
  };

  const handleRemoveSubSection = (sectionId, subId) => {
    const targetSec = sections.find((sec) => sec.id === sectionId);
    const targetSub = (targetSec?.sub_sections || []).find((sub) => sub.id === subId);
    if (isProtectedSub(targetSub)) {
      message.warning("Không thể xóa mục hệ thống.");
      return;
    }
    const nextSections = sections.map((sec) => {
      if (sec.id !== sectionId) return sec;
      const filtered = (sec.sub_sections || []).filter((sub) => sub.id !== subId);
      const renumbered = filtered.map((sub, idx) => ({ ...sub, position: idx + 1 }));
      return { ...sec, sub_sections: renumbered };
    });
    setSections(nextSections);
    markDirty();
    message.success("Đã xóa mục con.");
  };

  const handleUpdateSubName = (sectionId, subId, newName) => {
    const targetSec = sections.find((sec) => sec.id === sectionId);
    const targetSub = (targetSec?.sub_sections || []).find((sub) => sub.id === subId);
    if (!targetSub || targetSub.name === newName) return;
    const nextSections = sections.map((sec) => {
      if (sec.id !== sectionId) return sec;
      const updatedSubs = (sec.sub_sections || []).map((sub) => {
        if (sub.id !== subId) return sub;
        return { ...sub, name: newName, place_holder: newName };
      });
      return { ...sec, sub_sections: updatedSubs };
    });
    setSections(nextSections);
    markDirty();
  };

  const handleUpdateTemplateName = (newName) => {
    if ((templateMeta?.name || "") === (newName || "")) return;
    const updatedMeta = { ...templateMeta, name: newName };
    setTemplateMeta(updatedMeta);
    markDirty();
    message.success("Đã cập nhật tên đề cương mẫu.");
  };

  return {
    handleDragEnd,
    handleAddMainSection,
    handleRemoveMainSection,
    handleUpdateSectionName,
    handleAddSubSection,
    handleRemoveSubSection,
    handleUpdateSubName,
    handleUpdateTemplateName,
  };
};

export default useTemplateSections;
