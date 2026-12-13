import React, {useState, useCallback, useEffect} from "react";
import {Button, Input, Tooltip} from "antd";
import {
  PlusOutlined,
  TableOutlined,
  InfoCircleOutlined,
  DragOutlined,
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
import {CSS} from "@dnd-kit/utilities";
import {cleanWhitespace} from "../../utils/stringUtils";

const buildDefaultTableData = () => {
  const initialCols = [
    {id: "c_1", headerName: "Cột 1", field: "c_1"},
    {id: "c_2", headerName: "Cột 2", field: "c_2"},
    {id: "c_3", headerName: "Cột 3", field: "c_3"},
  ];
  return {
    firstColumnHeader: "Tiêu đề hàng",
    columns: initialCols,
    rows: Array.from({length: 3}, (_, i) => ({
      id: `r_${Date.now()}_${i}`,
      rowTitle: `Hàng ${i + 1}`,
      customHeight: 56,
      c_1: "",
      c_2: "",
      c_3: "",
    })),
  };
};

/**
 * Ô nhập liệu đa dòng hỗ trợ kéo mép dưới để thay đổi chiều cao hàng.
 */
const EditableTableCell = ({
  value,
  placeholder,
  isRowTitle = false,
  rowHeight = 56,
  onChange,
  onBlur,
  onResizeHeight,
  dragHandle = null,
}) => {
  const handleResizeMouseDown = (e) => {
    e.preventDefault();
    const startY = e.clientY;
    const startHeight = rowHeight || 56;

    const onMouseMove = (moveEvent) => {
      const nextHeight = Math.max(40, startHeight + (moveEvent.clientY - startY));
      onResizeHeight(nextHeight);
    };

    const onMouseUp = () => {
      document.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseup", onMouseUp);
      document.body.style.cursor = "default";
    };

    document.addEventListener("mousemove", onMouseMove);
    document.addEventListener("mouseup", onMouseUp);
    document.body.style.cursor = "row-resize";
  };

  return (
    <div
      className={`relative group flex items-stretch w-full ${
        isRowTitle ? "bg-[#f8fafc] font-medium" : "bg-white"
      }`}
      style={{minHeight: rowHeight}}
    >
      {dragHandle}
      <Input.TextArea
        variant="borderless"
        value={value || ""}
        onChange={(e) => onChange(e.target.value)}
        onBlur={(e) => onBlur(cleanWhitespace(e.target.value))}
        autoSize={{minRows: 2}}
        style={{
          resize: "none",
          padding: "8px 10px 10px 10px",
          lineHeight: "1.4",
          minHeight: rowHeight,
        }}
        className="w-full rounded-none text-[13px] text-[#1f2937] focus:bg-[#eff6ff]/30 transition-colors"
        placeholder={placeholder}
      />
      <Tooltip title="Kéo mép dưới này để thay đổi chiều cao hàng">
        <div
          onMouseDown={handleResizeMouseDown}
          className="absolute bottom-0 left-0 w-full h-[6px] cursor-row-resize flex items-end justify-center opacity-0 group-hover:opacity-100 transition-opacity z-10"
        >
          <div className="w-full h-[2px] bg-[#1890ff] pointer-events-none" />
        </div>
      </Tooltip>
    </div>
  );
};

/**
 * Một hàng có thể kéo thả sắp xếp thứ tự trong TableSchemaBuilder.
 */
const SortableTableRow = ({
  row,
  columns,
  onCellChange,
  onHeightChange,
}) => {
  const {attributes, listeners, setNodeRef, transform, transition, isDragging} =
    useSortable({id: row.id});

  const rowStyle = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  const dragHandle = (
    <Tooltip title="Kéo thả đổi thứ tự hàng">
      <div
        {...attributes}
        {...listeners}
        className="flex items-center px-1.5 cursor-grab text-[#9ca3af] hover:text-[#1890ff] shrink-0 select-none"
      >
        <DragOutlined className="text-xs" />
      </div>
    </Tooltip>
  );

  return (
    <tr ref={setNodeRef} style={rowStyle} className="align-top">
      <td className="border border-[#cbd5e1] p-0 bg-[#f8fafc] w-[170px] min-w-[150px]">
        <EditableTableCell
          isRowTitle
          value={row.rowTitle}
          placeholder="Tên hàng..."
          rowHeight={row.customHeight || 56}
          dragHandle={dragHandle}
          onChange={(val) => onCellChange(row.id, "rowTitle", val)}
          onBlur={(val) => onCellChange(row.id, "rowTitle", val)}
          onResizeHeight={(h) => onHeightChange(row.id, h)}
        />
      </td>
      {columns.map((col) => (
        <td
          key={col.field}
          className="border border-[#cbd5e1] p-0 bg-white min-w-[130px]"
        >
          <EditableTableCell
            value={row[col.field]}
            placeholder="Nội dung mẫu (tùy chọn)..."
            rowHeight={row.customHeight || 56}
            onChange={(val) => onCellChange(row.id, col.field, val)}
            onBlur={(val) => onCellChange(row.id, col.field, val)}
            onResizeHeight={(h) => onHeightChange(row.id, h)}
          />
        </td>
      ))}
    </tr>
  );
};

/**
 * Trình thiết kế cấu trúc bảng mẫu động (thêm/xóa cột, thêm/xóa/kéo sắp xếp hàng và chỉnh chiều cao hàng).
 */
const TableSchemaBuilder = ({value, onChange}) => {
  const [tableData, setTableData] = useState(() =>
    value?.columns && value?.rows ? value : buildDefaultTableData(),
  );

  const sensors = useSensors(
    useSensor(PointerSensor, {activationConstraint: {distance: 4}}),
  );

  const syncToForm = useCallback((newData) => onChange?.(newData), [onChange]);

  useEffect(() => {
    if (!value || !value.columns) {
      syncToForm(tableData);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const updateData = useCallback(
    (updater) => {
      setTableData((prev) => {
        const next = updater(prev);
        syncToForm(next);
        return next;
      });
    },
    [syncToForm],
  );

  const addColumn = useCallback(() => {
    const newField = `c_${Date.now()}`;
    updateData((prev) => ({
      ...prev,
      columns: [
        ...prev.columns,
        {id: newField, headerName: `Cột ${prev.columns.length + 1}`, field: newField},
      ],
      rows: prev.rows.map((r) => ({...r, [newField]: ""})),
    }));
  }, [updateData]);

  const removeColumn = useCallback(
    (field) => {
      updateData((prev) => ({
        ...prev,
        columns: prev.columns.filter((c) => c.field !== field),
        rows: prev.rows.map((r) => {
          const {[field]: _, ...rest} = r;
          return rest;
        }),
      }));
    },
    [updateData],
  );

  const updateColumnName = useCallback(
    (field, newName) => {
      updateData((prev) => ({
        ...prev,
        columns: prev.columns.map((c) =>
          c.field === field ? {...c, headerName: newName} : c,
        ),
      }));
    },
    [updateData],
  );

  const updateFirstColumnName = useCallback(
    (newName) => {
      updateData((prev) => ({...prev, firstColumnHeader: newName}));
    },
    [updateData],
  );

  const updateCell = useCallback(
    (rowId, field, newValue) => {
      updateData((prev) => ({
        ...prev,
        rows: prev.rows.map((r) =>
          r.id === rowId ? {...r, [field]: newValue} : r,
        ),
      }));
    },
    [updateData],
  );

  const updateRowHeight = useCallback(
    (rowId, customHeight) => {
      updateData((prev) => ({
        ...prev,
        rows: prev.rows.map((r) =>
          r.id === rowId ? {...r, customHeight} : r,
        ),
      }));
    },
    [updateData],
  );

  const handleDragEnd = (event) => {
    const {active, over} = event;
    if (!over || active.id === over.id) return;
    updateData((prev) => {
      const oldIdx = prev.rows.findIndex((r) => r.id === active.id);
      const newIdx = prev.rows.findIndex((r) => r.id === over.id);
      if (oldIdx < 0 || newIdx < 0) return prev;
      return {...prev, rows: arrayMove(prev.rows, oldIdx, newIdx)};
    });
  };

  const columnCount = tableData.columns.length + 1;
  const rowCount = tableData.rows.length;

  return (
    <div className="border border-[#e2e8f0] rounded-xl bg-white shadow-xs overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 bg-[#f8fafc] border-b border-[#e2e8f0]">
        <div className="flex items-center gap-2">
          <TableOutlined className="text-[#1890ff] text-sm" />
          <span className="text-xs font-semibold text-[#1f2937]">
            Thiết kế cấu trúc bảng mẫu
          </span>
          <span className="text-[11px] px-2 py-0.5 bg-[#eff6ff] text-[#1890ff] rounded-full font-medium">
            {columnCount} cột • {rowCount} hàng
          </span>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1 text-[11px] text-[#6b7280]">
            <InfoCircleOutlined className="text-[#9ca3af]" />
            <span>Kéo icon bên trái để đổi thứ tự hàng • Kéo cạnh đáy ô để chỉnh chiều cao</span>
          </div>
          <Button
            type="primary"
            size="small"
            onClick={addColumn}
            icon={<PlusOutlined />}
            className="rounded-md"
          >
            Thêm cột
          </Button>
        </div>
      </div>

      <div className="p-3">
        <div className="w-full overflow-x-auto custom-thin-scrollbar rounded-lg border border-[#cbd5e1]">
          <DndContext
            sensors={sensors}
            collisionDetection={closestCenter}
            onDragEnd={handleDragEnd}
          >
            <table className="w-full border-collapse table-fixed min-w-[640px]">
              <thead>
                <tr className="bg-[#f8fafc]">
                  <th className="border border-[#cbd5e1] p-1.5 w-[170px] min-w-[150px] text-center">
                    <Input
                      variant="borderless"
                      value={tableData.firstColumnHeader || ""}
                      onChange={(e) => updateFirstColumnName(e.target.value)}
                      onBlur={(e) =>
                        updateFirstColumnName(cleanWhitespace(e.target.value))
                      }
                      className="font-bold text-[#1f2937] text-center text-xs bg-transparent hover:bg-white focus:bg-white rounded px-1.5 py-1"
                      placeholder="Tiêu đề hàng..."
                    />
                  </th>
                  {tableData.columns.map((col) => (
                    <th
                      key={col.field}
                      className="border border-[#cbd5e1] p-1.5 min-w-[130px] group"
                    >
                      <div className="flex items-center justify-between gap-1">
                        <Input
                          variant="borderless"
                          value={col.headerName || ""}
                          onChange={(e) =>
                            updateColumnName(col.field, e.target.value)
                          }
                          onBlur={(e) =>
                            updateColumnName(
                              col.field,
                              cleanWhitespace(e.target.value),
                            )
                          }
                          className="font-bold text-[#1f2937] text-center text-xs bg-transparent hover:bg-white focus:bg-white rounded px-1.5 py-1 flex-1 min-w-0"
                          placeholder="Tên cột..."
                        />
                        {tableData.columns.length > 1 && (
                          <Tooltip title="Xóa cột này">
                            <button
                              type="button"
                              onClick={() => removeColumn(col.field)}
                              className="text-red-400 opacity-0 group-hover:opacity-100 cursor-pointer px-1 py-0.5 rounded font-bold hover:text-red-600 hover:bg-red-50 transition-all text-sm border-none bg-transparent shrink-0 leading-none"
                            >
                              ×
                            </button>
                          </Tooltip>
                        )}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <SortableContext
                  items={tableData.rows.map((r) => r.id)}
                  strategy={verticalListSortingStrategy}
                >
                  {tableData.rows.map((row) => (
                    <SortableTableRow
                      key={row.id}
                      row={row}
                      columns={tableData.columns}
                      onCellChange={updateCell}
                      onHeightChange={updateRowHeight}
                    />
                  ))}
                </SortableContext>
              </tbody>
            </table>
          </DndContext>
        </div>
      </div>
    </div>
  );
};

export default TableSchemaBuilder;
