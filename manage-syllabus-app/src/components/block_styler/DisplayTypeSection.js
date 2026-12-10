import React from "react";
import { Divider, Radio } from "antd";

export const LIST_BULLET_OPTIONS = [
  { value: "bullet", label: "•", title: "Chấm tròn đặc (•)" },
  { value: "dash", label: "-", title: "Gạch đầu dòng (-)" },
  { value: "plus", label: "+", title: "Dấu cộng (+)" },
  { value: "square", label: "▪", title: "Ô vuông nhỏ (▪)" },
  { value: "circle", label: "◦", title: "Chấm tròn rỗng (◦)" },
  { value: "arrow", label: "▸", title: "Mũi tên nhỏ (▸)" },
  { value: "number", label: "1.", title: "Đánh số thứ tự (1. 2. 3.)" },
  { value: "none", label: "Không", title: "Không dùng ký tự đầu dòng" },
];

export const DisplayTypeSection = ({
  displayType,
  setDisplayType,
  textFormat,
  setTextFormat,
  listBullet = "bullet",
  setListBullet,
  tableCode,
  isDisplayTypeSupported,
}) => {
  if (!isDisplayTypeSupported) return null;

  return (
    <div>
      <Divider className="my-3" />
      <h4 className="text-xs font-bold uppercase text-gray-500 mb-2">Kiểu hiển thị</h4>
      <Radio.Group value={displayType} onChange={(e) => setDisplayType(e.target.value)}>
        <Radio value="TABLE">Bảng</Radio>
        <Radio value="TEXT">Văn bản</Radio>
      </Radio.Group>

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

      {displayType === "TEXT" && setListBullet && (
        <div className="mt-3 bg-[#f8fafc] p-3 rounded-[8px] border border-[#e2e8f0]">
          <span className="text-[12px] font-semibold text-[#1f2937] block mb-2">
            Ký tự đầu dòng:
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
        </div>
      )}
    </div>
  );
};

export default DisplayTypeSection;
