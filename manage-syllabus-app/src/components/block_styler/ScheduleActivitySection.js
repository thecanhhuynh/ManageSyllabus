import React, { useState, useMemo } from "react";
import { Divider, Button, Input, Tag, Tooltip, message } from "antd";
import {
  PlusOutlined,
  DeleteOutlined,
  DragOutlined,
  AppstoreAddOutlined,
  EditOutlined,
  CheckOutlined,
  CloseOutlined,
} from "@ant-design/icons";
import {
  DndContext,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  verticalListSortingStrategy,
  useSortable,
  arrayMove,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";

/**
 * Dòng hoạt động giảng dạy có hỗ trợ kéo thả sắp xếp, đổi tên trực tiếp và xóa.
 */
const SortableActivityRow = ({
  sortableId,
  item,
  index,
  total,
  onRename,
  onRemove,
}) => {
  const [editing, setEditing] = useState(false);
  const [draftName, setDraftName] = useState(item.name || "");
  const canDelete = total > 1;

  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: sortableId });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.45 : 1,
  };

  const startEdit = () => {
    setDraftName(item.name || "");
    setEditing(true);
  };

  const commitEdit = () => {
    const trimmed = draftName.trim();
    if (!trimmed) {
      message.warning("Tên cột hoạt động không được để trống.");
      return;
    }
    const ok = onRename(index, trimmed);
    if (ok !== false) {
      setEditing(false);
    }
  };

  const cancelEdit = () => {
    setDraftName(item.name || "");
    setEditing(false);
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      className="p-2 bg-indigo-50/50 border border-indigo-200 rounded-md flex items-center justify-between gap-2 hover:bg-indigo-50 transition-colors"
    >
      <div className="flex-1 min-w-0 flex items-center gap-1.5">
        <Tooltip title="Kéo thả đổi thứ tự cột">
          <div
            {...attributes}
            {...listeners}
            className="cursor-grab p-1 text-indigo-400 hover:text-indigo-600 transition-colors shrink-0"
          >
            <DragOutlined />
          </div>
        </Tooltip>

        {editing ? (
          <div className="flex items-center gap-1 flex-1 min-w-0">
            <Input
              size="small"
              autoFocus
              value={draftName}
              onChange={(e) => setDraftName(e.target.value)}
              onPressEnter={(e) => {
                e.preventDefault();
                commitEdit();
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape") cancelEdit();
              }}
              className="text-xs flex-1"
              maxLength={150}
            />
            <Tooltip title="Lưu tên cột">
              <Button
                size="small"
                type="primary"
                icon={<CheckOutlined className="text-[11px]" />}
                onClick={commitEdit}
              />
            </Tooltip>
            <Tooltip title="Hủy">
              <Button
                size="small"
                type="text"
                icon={<CloseOutlined className="text-[11px]" />}
                onClick={cancelEdit}
              />
            </Tooltip>
          </div>
        ) : (
          <div className="flex-1 min-w-0 flex items-center gap-1.5 flex-wrap">
            <Tooltip title="Nhấn đúp để sửa tên cột">
              <span
                className="text-[11px] font-bold text-indigo-900 truncate cursor-pointer"
                onDoubleClick={startEdit}
              >
                {index + 1}. {item.name}
              </span>
            </Tooltip>
            <Tag color="geekblue" className="mr-0 text-[10px]">
              2 cột (HĐ + Giờ)
            </Tag>
          </div>
        )}
      </div>

      {!editing && (
        <div className="flex items-center gap-0.5 shrink-0">
          <Tooltip title="Sửa tên cột">
            <Button
              size="small"
              type="text"
              icon={<EditOutlined className="text-[11px] text-indigo-600" />}
              onClick={startEdit}
            />
          </Tooltip>
          <Tooltip
            title={
              canDelete
                ? "Gỡ khỏi phiên bản đề cương mẫu này"
                : "Cần giữ tối thiểu 1 hoạt động dạy & học"
            }
          >
            <Button
              size="small"
              type="text"
              danger
              disabled={!canDelete}
              icon={<DeleteOutlined />}
              onClick={() => onRemove(index)}
            />
          </Tooltip>
        </div>
      )}
    </div>
  );
};

export const ScheduleActivitySection = ({
  tableCode,
  activityTypes = [],
  onChangeActivityTypes,
}) => {
  const [newName, setNewName] = useState("");

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  );

  const sortableIds = useMemo(
    () => activityTypes.map((item, idx) => String(item.id ?? `act_${idx}`)),
    [activityTypes],
  );

  const isScheduleBlock =
    tableCode === "teaching_schedule" || tableCode === "teaching_sessions";

  if (!isScheduleBlock) return null;

  const isDuplicateName = (candidate, ignoreIdx = -1) =>
    activityTypes.some(
      (a, idx) =>
        idx !== ignoreIdx &&
        String(a.name || "").trim().toLowerCase() === candidate.toLowerCase(),
    );

  const handleRename = (idx, nextName) => {
    if (isDuplicateName(nextName, idx)) {
      message.warning("Tên hoạt động này đã tồn tại trong mẫu.");
      return false;
    }
    const next = activityTypes.map((item, i) =>
      i === idx ? { ...item, name: nextName } : item,
    );
    onChangeActivityTypes(next);
    return true;
  };

  const handleCreateCustomActivity = () => {
    const trimmed = newName.trim();
    if (!trimmed) return;
    if (isDuplicateName(trimmed)) {
      message.warning("Hoạt động này đã có trong danh sách của mẫu.");
      return;
    }
    onChangeActivityTypes([
      ...activityTypes,
      { id: Date.now(), name: trimmed },
    ]);
    setNewName("");
  };

  const handleDragEnd = (event) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = sortableIds.indexOf(String(active.id));
    const newIndex = sortableIds.indexOf(String(over.id));
    if (oldIndex < 0 || newIndex < 0 || oldIndex === newIndex) return;
    onChangeActivityTypes(arrayMove(activityTypes, oldIndex, newIndex));
  };

  const handleRemove = (idx) => {
    if (activityTypes.length <= 1) return;
    onChangeActivityTypes(activityTypes.filter((_, i) => i !== idx));
  };

  return (
    <div>
      <Divider className="my-3" />
      <div className="flex items-center justify-between mb-2 gap-2">
        <h4 className="text-xs font-bold uppercase text-gray-600 m-0 flex items-center gap-1.5">
          <AppstoreAddOutlined className="text-indigo-600" />
          <span>Hoạt động dạy &amp; học</span>
        </h4>
        <Tag color="purple" className="mr-0 text-[10px]">
          {activityTypes.length} hoạt động ({activityTypes.length * 2} cột)
        </Tag>
      </div>

      <div className="text-[11px] text-gray-500 mb-2.5 bg-slate-50 p-2 rounded border border-slate-100">
        Kéo thả để đổi thứ tự, nhấn biểu tượng bút hoặc nhấn đúp để sửa tên cột.
      </div>

      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragEnd={handleDragEnd}
      >
        <SortableContext
          items={sortableIds}
          strategy={verticalListSortingStrategy}
        >
          <div className="space-y-1.5 mb-3">
            {activityTypes.map((item, idx) => (
              <SortableActivityRow
                key={sortableIds[idx]}
                sortableId={sortableIds[idx]}
                item={item}
                index={idx}
                total={activityTypes.length}
                onRename={handleRename}
                onRemove={handleRemove}
              />
            ))}
          </div>
        </SortableContext>
      </DndContext>

      <div className="flex items-center gap-1.5">
        <Input
          size="small"
          placeholder="Nhập tên hoạt động mới (VD: Thực hành Lab)..."
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          onPressEnter={(e) => {
            e.preventDefault();
            handleCreateCustomActivity();
          }}
        />
        <Button
          size="small"
          type="primary"
          ghost
          icon={<PlusOutlined />}
          disabled={!newName.trim()}
          onClick={handleCreateCustomActivity}
        >
          Thêm
        </Button>
      </div>
    </div>
  );
};

export default ScheduleActivitySection;
