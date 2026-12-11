import React, { useState, useEffect } from "react";
import { Button, Input, Popconfirm, Tooltip } from "antd";
import {
  DragOutlined,
  DeleteOutlined,
  PlusOutlined,
  FormatPainterOutlined,
} from "@ant-design/icons";
import { useSortable, SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import SortableSubSectionRow from "./SortableSubSectionRow";

const toRoman = (num) => {
  const romanNumerals = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX"
  ];
  const idx = (num || 1) - 1;
  return 0 <= idx && idx < romanNumerals.length ? romanNumerals[idx] : String(num);
};

/**
 * Thẻ hiển thị 1 mục lớn (MainSection) có thể kéo thả sắp xếp; ẩn nút xóa nếu chứa tiểu mục không thể xóa.
 */
const SortableMainSectionCard = ({
  section,
  index,
  sectionStyle = {},
  blockMap = {},
  activeSubId = null,
  onUpdateSectionName,
  onOpenSectionStyleDrawer,
  onRemoveSection,
  onOpenAddSubModal,
  onUpdateSubName,
  onOpenSubStyleDrawer,
  onRemoveSub,
}) => {
  const [localName, setLocalName] = useState(section.name || "");
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id: section.id });

  useEffect(() => {
    setLocalName(section.name || "");
  }, [section.name]);

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.4 : 1,
  };

  const handleChange = (e) => {
    const val = e.target.value;
    setLocalName(val);
    onUpdateSectionName(section.id, val, false);
  };

  const handleBlur = () => {
    const trimmed = localName.trim();
    if (trimmed !== localName) {
      setLocalName(trimmed);
    }
    if (trimmed === section.name) return;
    onUpdateSectionName(section.id, trimmed, true);
  };

  const handleKeyDown = (e) => {
    if (e.key !== "Enter") return;
    e.target.blur();
  };

  const PROTECTED_SYSTEM_CODES = new Set(["subject_name_vi", "subject_code"]);
  const roman = toRoman(index + 1);
  const subs = section.sub_sections || [];
  const hasProtectedBlock = subs.some((sub) => {
    const matched = blockMap[`sub_${sub.id}`] || blockMap[sub.code] || blockMap[sub.name];
    const resolvedType = (matched?.block_type || sub.type || "").toLowerCase();
    const resolvedCode = String(sub.code || matched?.config?.code || matched?.code || "").trim();
    return resolvedType === "reference" || PROTECTED_SYSTEM_CODES.has(resolvedCode);
  });

  return (
    <div ref={setNodeRef} style={style} className="mb-4">
      <div className="bg-white border border-[#e2e8f0] hover:border-[#93c5fd] rounded-[12px] p-[20px] transition-colors">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3.5">
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <Tooltip title="Kéo thả đổi vị trí Phần lớn">
              <div
                {...attributes}
                {...listeners}
                className="cursor-grab p-1 text-[#9ca3af] hover:text-[#1890ff] transition-colors shrink-0"
              >
                <DragOutlined className="text-base" />
              </div>
            </Tooltip>

            <span className="font-bold text-[#1f2937] text-[15px] shrink-0 select-none">
              {roman}.
            </span>

            <Input
              value={localName}
              onChange={handleChange}
              onBlur={handleBlur}
              onKeyDown={handleKeyDown}
              variant="borderless"
              className="text-[15px] flex-1 max-w-2xl bg-transparent hover:bg-slate-50 focus:bg-white rounded-md px-2 py-1 uppercase"
              style={{
                fontFamily: sectionStyle.font_name || "inherit",
                fontSize: sectionStyle.font_size_pt ? `${sectionStyle.font_size_pt}pt` : undefined,
                fontWeight: sectionStyle.bold !== undefined ? (sectionStyle.bold ? "bold" : "normal") : "bold",
                fontStyle: sectionStyle.italic ? "italic" : "normal",
                textDecoration: sectionStyle.underline ? "underline" : "none",
                textAlign: (sectionStyle.alignment || "LEFT").toLowerCase(),
                color: sectionStyle.color || "#1f2937",
              }}
              placeholder="Nhập tiêu đề Phần lớn..."
            />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {Object.keys(sectionStyle || {}).length > 0 && (
              <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#eff6ff] text-[#1890ff]">
                Đã định dạng
              </span>
            )}
            <Tooltip title="Định dạng tiêu đề Phần lớn (Font, Cỡ chữ, Căn lề, Giãn dòng)">
              <Button
                size="small"
                icon={<FormatPainterOutlined />}
                onClick={() => onOpenSectionStyleDrawer(section)}
                className="h-8 px-3 rounded-[8px] font-medium bg-[#f1f5f9] text-[#374151] border-transparent hover:text-[#1890ff]"
              >
                Định dạng mục
              </Button>
            </Tooltip>

            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => onOpenAddSubModal(section.id)}
              className="h-8 px-3 rounded-[8px] font-medium bg-[#eff6ff] text-[#1890ff] border-[#93c5fd] hover:bg-[#1890ff] hover:text-white"
            >
              Tiểu mục
            </Button>

            {!hasProtectedBlock && (
              <Popconfirm
                title="Xóa toàn bộ Phần lớn này?"
                description="Toàn bộ các mục con bên trong cũng sẽ bị xóa khỏi đề cương."
                okText="Xóa"
                cancelText="Hủy"
                onConfirm={() => onRemoveSection(section.id)}
              >
                <Tooltip title="Xóa phần lớn">
                  <Button
                    danger
                    type="text"
                    size="small"
                    icon={<DeleteOutlined />}
                    className="hover:bg-red-50"
                  />
                </Tooltip>
              </Popconfirm>
            )}
          </div>
        </div>

        <div className="flex flex-col gap-2">
          <SortableContext
            items={subs.map((s) => s.id)}
            strategy={verticalListSortingStrategy}
          >
            {subs.length === 0 ? (
              <div className="p-4 text-center text-[13px] text-[#9ca3af] border border-dashed border-[#cbd5e1] rounded-[8px] bg-[#f8fafc]">
                Chưa có tiểu mục nào trong phần này. Nhấn &ldquo;+ Tiểu mục&rdquo; để thêm.
              </div>
            ) : (
              subs.map((sub) => {
                const matchedBlock =
                  blockMap[`sub_${sub.id}`] ||
                  blockMap[sub.code] ||
                  blockMap[sub.name] || {
                    id: sub.id,
                    name: sub.name,
                    block_type: sub.type || "text",
                    code: sub.code,
                  };
                return (
                  <SortableSubSectionRow
                    key={sub.id}
                    sub={sub}
                    sectionId={section.id}
                    block={matchedBlock}
                    isActive={activeSubId === sub.id}
                    onUpdateName={onUpdateSubName}
                    onOpenStyleDrawer={onOpenSubStyleDrawer}
                    onRemove={onRemoveSub}
                  />
                );
              })
            )}
          </SortableContext>
        </div>
      </div>
    </div>
  );
};

export default SortableMainSectionCard;
