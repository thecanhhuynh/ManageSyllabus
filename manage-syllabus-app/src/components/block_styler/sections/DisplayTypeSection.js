import React from "react";
import { Divider, Radio, Switch } from "antd";

export const LIST_BULLET_OPTIONS = [
  { value: "bullet", label: "•", title: "Dấu chấm tròn (•)" },
  { value: "dash", label: "-", title: "Gạch đầu dòng (-)" },
  { value: "plus", label: "+", title: "Dấu cộng (+)" },
  { value: "square", label: "▪", title: "Ô vuông nhỏ (▪)" },
  { value: "circle", label: "◦", title: "Chấm tròn rỗng (◦)" },
  { value: "arrow", label: "▸", title: "Mũi tên nhỏ (▸)" },
  { value: "number", label: "1.", title: "Đánh số thứ tự (1, 2, 3)" },
  { value: "alpha_lower", label: "a.", title: "Danh sách chữ cái (a, b, c)" },
  { value: "alpha_upper", label: "A.", title: "Danh sách chữ cái hoa (A, B, C)" },
  { value: "none", label: "Không", title: "Không dùng ký hiệu đầu dòng" },
];

const CHECKED_SYMBOL_OPTIONS = [
  { value: "X", label: "X" },
  { value: "x", label: "x" },
  { value: "☑", label: "☑" },
  { value: "✓", label: "✓" },
];

const UNCHECKED_SYMBOL_OPTIONS = [
  { value: "☐", label: "☐" },
  { value: "□", label: "□" },
];

export const DisplayTypeSection = ({
  displayType,
  setDisplayType,
  textFormat,
  setTextFormat,
  listBullet = "bullet",
  setListBullet,
  tableCode,
  blockType,
  isDisplayTypeSupported,
  advancedConfig = {},
  onUpdateAdvanced,
}) => {
  const isSelectionBlock = blockType === "selection";
  const isMaterialBlock = tableCode === "learning_material";
  if (!isDisplayTypeSupported && !isSelectionBlock && !isMaterialBlock) return null;

  const showCheckboxSymbols =
    isSelectionBlock &&
    (displayType === "CHECKBOX_HORIZONTAL" || displayType === "CHECKBOX_GRID_2COL");

  const showBulletPicker =
    setListBullet &&
    ((displayType === "TEXT" && isDisplayTypeSupported) || isMaterialBlock);

  return (
    <div>
      <Divider className="my-3" />
      <h4 className="text-xs font-bold uppercase text-gray-500 mb-2">Kiểu trình bày</h4>

      {isSelectionBlock && (
        <div className="flex flex-col gap-2">
          <Radio.Group
            value={displayType || "INLINE_TEXT"}
            onChange={(e) => setDisplayType(e.target.value)}
            className="flex flex-col gap-1.5"
          >
            <Radio value="INLINE_TEXT">Liệt kê liền dòng (ngăn cách dấu phẩy)</Radio>
            <Radio value="CHECKBOX_HORIZONTAL">Ô đánh dấu ngang (☒ / ☐)</Radio>
            <Radio value="CHECKBOX_GRID_2COL">Ô đánh dấu chia 2 cột</Radio>
          </Radio.Group>

          {showCheckboxSymbols && onUpdateAdvanced && (
            <div className="mt-1 bg-[#f8fafc] p-2.5 rounded-[8px] border border-[#e2e8f0] grid grid-cols-2 gap-3">
              <div>
                <span className="text-[11px] font-semibold text-gray-700 block mb-1">
                  Ký hiệu đã chọn:
                </span>
                <Radio.Group
                  size="small"
                  value={advancedConfig.checked_symbol || "X"}
                  onChange={(e) => onUpdateAdvanced("checked_symbol", e.target.value)}
                >
                  {CHECKED_SYMBOL_OPTIONS.map((opt) => (
                    <Radio.Button key={opt.value} value={opt.value}>
                      {opt.label}
                    </Radio.Button>
                  ))}
                </Radio.Group>
              </div>
              <div>
                <span className="text-[11px] font-semibold text-gray-700 block mb-1">
                  Ký hiệu chưa chọn:
                </span>
                <Radio.Group
                  size="small"
                  value={advancedConfig.unchecked_symbol || "☐"}
                  onChange={(e) => onUpdateAdvanced("unchecked_symbol", e.target.value)}
                >
                  {UNCHECKED_SYMBOL_OPTIONS.map((opt) => (
                    <Radio.Button key={opt.value} value={opt.value}>
                      {opt.label}
                    </Radio.Button>
                  ))}
                </Radio.Group>
              </div>
            </div>
          )}
        </div>
      )}

      {!isSelectionBlock && !isMaterialBlock && (
        <Radio.Group value={displayType} onChange={(e) => setDisplayType(e.target.value)}>
          <Radio value="TABLE">Dạng bảng</Radio>
          <Radio value="TEXT">Dạng văn bản</Radio>
        </Radio.Group>
      )}

      {tableCode === "credit" && displayType === "TEXT" && (
        <div className="mt-3 bg-slate-50 p-2.5 rounded-[8px] border border-[#e2e8f0]">
          <span className="text-[11px] font-semibold text-gray-700 block mb-1.5">
            Định dạng câu văn bản:
          </span>
          <Radio.Group
            value={textFormat}
            onChange={(e) => setTextFormat(e.target.value)}
            className="flex flex-col gap-2"
          >
            <Radio value="INLINE" className="text-xs">
              <span className="font-medium">Mẫu 1: Dòng câu tóm tắt</span>
              <span className="block text-[10px] text-gray-400">
                Tổng số: 3 tín chỉ (Lý thuyết: 2, Thực hành: 1, Tự học: 90 giờ)
              </span>
            </Radio>
            <Radio value="BULLET" className="text-xs">
              <span className="font-medium">Mẫu 2: Danh sách gạch đầu dòng</span>
              <span className="block text-[10px] text-gray-400">
                • Tổng số: 3 tín chỉ • Lý thuyết: 2 tín chỉ...
              </span>
            </Radio>
          </Radio.Group>
        </div>
      )}

      {showBulletPicker && (
        <div className="mt-3 bg-[#f8fafc] p-3 rounded-[8px] border border-[#e2e8f0]">
          <span className="text-[12px] font-semibold text-[#1f2937] block mb-2">
            Kiểu danh sách đầu dòng:
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {LIST_BULLET_OPTIONS.map((opt) => {
              const isSelected = (listBullet || "bullet") === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  title={opt.title}
                  onClick={() => setListBullet(opt.value)}
                  className={`min-w-[38px] px-2.5 py-1 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
                    isSelected
                      ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                      : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          {isMaterialBlock && onUpdateAdvanced && (
            <div className="mt-2.5 pt-2 border-t border-[#e2e8f0] flex items-center justify-between">
              <span className="text-[12px] text-[#374151]">
                In nghiêng tiêu đề nhóm học liệu (a., b., c.)
              </span>
              <Switch
                size="small"
                checked={Boolean(advancedConfig.group_italic)}
                onChange={(checked) => onUpdateAdvanced("group_italic", checked)}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default DisplayTypeSection;
