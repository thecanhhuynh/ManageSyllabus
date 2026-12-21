import React, {useState, useEffect} from "react";
import {Button, Input, Popconfirm, Tooltip} from "antd";
import {DragOutlined, DeleteOutlined} from "@ant-design/icons";
import {useSortable} from "@dnd-kit/sortable";
import {CSS} from "@dnd-kit/utilities";

const DELETABLE_BLOCK_TYPES = new Set(["text", "selection", "table", "reference"]);
const PROTECTED_SYSTEM_CODES = new Set(["subject_name_vi", "subject_code"]);

/**
 * Kiểm tra tiểu mục có được phép xóa/gỡ trong Template Builder hay không
 * (chỉ khóa 2 mã định danh môn học subject_name_vi, subject_code; các mục reference khác có thể gỡ và thêm lại).
 */
const isDeletableBlock = (resolvedType, code) => {
  if (PROTECTED_SYSTEM_CODES.has(String(code || "").trim())) {
    return false;
  }
  return DELETABLE_BLOCK_TYPES.has((resolvedType || "").toLowerCase());
};

const buildSubTitleStyle = (block) => {
  const titleStyle = block?.style_config?.title_style || {};
  const style = {};
  if (titleStyle.font_name) style.fontFamily = titleStyle.font_name;
  if (titleStyle.bold !== undefined)
    style.fontWeight = titleStyle.bold ? "bold" : "normal";
  if (titleStyle.italic !== undefined)
    style.fontStyle = titleStyle.italic ? "italic" : "normal";
  if (titleStyle.underline !== undefined) {
    style.textDecoration = titleStyle.underline ? "underline" : "none";
  }
  if (titleStyle.color) style.color = titleStyle.color;
  return style;
};

const SortableSubSectionRow = ({
  sub,
  sectionId,
  block,
  isActive = false,
  onUpdateName,
  onOpenStyleDrawer,
  onRemove,
}) => {
  const [localName, setLocalName] = useState(sub.name || "");
  const {attributes, listeners, setNodeRef, transform, transition, isDragging} =
    useSortable({id: sub.id});

  useEffect(() => {
    setLocalName(sub.name || "");
  }, [sub.name]);

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.4 : 1,
  };

  const handleChange = (e) => {
    const val = e.target.value;
    setLocalName(val);
    onUpdateName(sectionId, sub.id, val, false);
  };

  const handleBlur = () => {
    const trimmed = localName.trim();
    if (trimmed !== localName) {
      setLocalName(trimmed);
    }
    if (trimmed === sub.name) return;
    onUpdateName(sectionId, sub.id, trimmed, true);
  };

  const handleKeyDown = (e) => {
    if (e.key !== "Enter") return;
    e.target.blur();
  };

  const resolvedType = block?.block_type || sub.type || "text";
  const resolvedCode = sub.code || block?.config?.code || block?.code || "";
  const isReferenceBlock = resolvedType.toLowerCase() === "reference";
  const canDeleteBlock = isDeletableBlock(resolvedType, resolvedCode);
  const isPersistedBlock = typeof block?.id === "number";
  const titlePreviewStyle = buildSubTitleStyle(block);

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`px-3.5 py-2.5 rounded-[8px] border transition-colors flex items-center justify-between gap-3 ${
        isActive
          ? "bg-[#eff6ff] border-[#1890ff]"
          : "bg-[#f8fafc] hover:bg-white border-[#e2e8f0] hover:border-[#93c5fd]"
      }`}
    >
      <div className="flex items-center gap-2.5 flex-1 min-w-0">
        <Tooltip title="Kéo thả đổi vị trí">
          <div
            {...attributes}
            {...listeners}
            className="cursor-grab p-1 text-[#9ca3af] hover:text-[#1890ff] transition-colors shrink-0"
          >
            <DragOutlined />
          </div>
        </Tooltip>

        <span
          className={`text-[13px] font-semibold w-6 text-right shrink-0 tabular-nums ${
            isActive ? "text-[#1890ff]" : "text-[#1f2937]"
          }`}
        >
          {sub.position}.
        </span>

        <Input
          value={localName}
          onChange={handleChange}
          onBlur={handleBlur}
          onKeyDown={handleKeyDown}
          style={titlePreviewStyle}
          className={`font-medium flex-1 min-w-0 text-[14px] ${
            isActive ? "text-[#1890ff]" : "text-[#1f2937]"
          }`}
          placeholder="Nhập tên tiêu đề hiển thị..."
        />
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <Tooltip
          title={
            isPersistedBlock
              ? "Định dạng Block & Bảng (Font, Size, Cột, Căn lề, Display Type)"
              : "Định dạng tiểu mục mới (sẽ tự động lưu cấu trúc mẫu)"
          }
        >
          <Button
            size="small"
            type="text"
            className="text-[#1890ff] hover:text-blue-700 hover:bg-[#eff6ff] font-semibold min-w-[96px]"
            onClick={() => onOpenStyleDrawer(block, sub)}
          >
            {isActive ? "Đang chỉnh sửa →" : "Định dạng"}
          </Button>
        </Tooltip>

        <div className="w-7 flex items-center justify-center shrink-0">
          {canDeleteBlock && (
            <Popconfirm
              title={isReferenceBlock ? "Gỡ mục hệ thống này?" : "Xóa tiểu mục này?"}
              description={
                isReferenceBlock
                  ? "Bạn có thể thêm lại mục này bất cứ lúc nào qua nút «+ Tiểu mục» (định dạng cũ được giữ nguyên)."
                  : "Khối này sẽ bị xóa khỏi danh sách tiểu mục của biểu mẫu."
              }
              okText={isReferenceBlock ? "Gỡ" : "Xóa"}
              cancelText="Hủy"
              onConfirm={() => onRemove(sectionId, sub.id)}
            >
              <Tooltip title={isReferenceBlock ? "Gỡ khỏi biểu mẫu (có thể thêm lại)" : "Xóa mục"}>
                <Button
                  size="small"
                  danger
                  type="text"
                  icon={<DeleteOutlined />}
                  className="hover:bg-red-50"
                />
              </Tooltip>
            </Popconfirm>
          )}
        </div>
      </div>
    </div>
  );
};

export default SortableSubSectionRow;
