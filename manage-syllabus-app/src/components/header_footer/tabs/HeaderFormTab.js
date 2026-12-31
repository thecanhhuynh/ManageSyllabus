import React from "react";
import { Input, Button, Upload, InputNumber, Popconfirm, Tooltip, Switch } from "antd";
import {
  UploadOutlined,
  DeleteOutlined,
  QuestionCircleOutlined,
} from "@ant-design/icons";
import { getMediaUrl } from "../config/headerFooterDefaults";
import TypographyPopover from "../shared/TypographyPopover";
import TextLineListCard from "../shared/TextLineListCard";

const LOGO_ALIGN_OPTIONS = [
  { label: "Trái", value: "LEFT" },
  { label: "Giữa", value: "CENTER" },
  { label: "Phải", value: "RIGHT" },
];

const HeaderFormTab = ({
  header,
  setHeader,
  onUploadLogo,
  onDeleteLogo,
  uploadingLogo,
}) => {
  const updateAppendixStyle = (key, val) => {
    setHeader((prev) => ({
      ...prev,
      appendix_style: { ...(prev.appendix_style || {}), [key]: val },
    }));
  };

  const updateLineList = (field, updater) => {
    setHeader((prev) => ({
      ...prev,
      [field]: updater(prev[field] || []),
    }));
  };

  const handleUpdateText = (field, idx, text) => {
    updateLineList(field, (lines) => {
      const next = [...lines];
      next[idx] = { ...next[idx], text };
      return next;
    });
  };

  const handleUpdateStyle = (field, idx, key, val) => {
    updateLineList(field, (lines) => {
      const next = [...lines];
      const prevStyle = next[idx]?.style || {};
      next[idx] = { ...next[idx], style: { ...prevStyle, [key]: val } };
      return next;
    });
  };

  const handleAddLine = (field, defaultStyle) => {
    updateLineList(field, (lines) => [
      ...lines,
      { id: `${field}_${Date.now()}`, text: "", style: defaultStyle },
    ]);
  };

  const handleRemoveLine = (field, idx) => {
    updateLineList(field, (lines) => lines.filter((_, i) => i !== idx));
  };

  const logoAlignHint =
    header.logo_alignment === "CENTER"
      ? "Biểu trưng sẽ đặt ở giữa, phía trên dòng tiêu ngữ."
      : header.logo_alignment === "RIGHT"
      ? "Biểu trưng sẽ đặt bên phải dòng tiêu ngữ."
      : "Biểu trưng sẽ đặt bên trái dòng tiêu ngữ.";

  return (
    <div className="flex flex-col gap-4">
      <TextLineListCard
        title="Dòng tiêu ngữ (Cơ quan & Tên trường)"
        lines={header.main_lines || []}
        placeholderPrefix="Dòng tiêu ngữ"
        defaultStyle={{ font_name: "Times New Roman", font_size_pt: 12, alignment: "CENTER" }}
        onAddLine={() =>
          handleAddLine("main_lines", {
            font_name: "Times New Roman",
            font_size_pt: 12,
            alignment: "CENTER",
          })
        }
        onUpdateText={(idx, text) => handleUpdateText("main_lines", idx, text)}
        onUpdateStyle={(idx, k, v) => handleUpdateStyle("main_lines", idx, k, v)}
        onRemoveLine={(idx) => handleRemoveLine("main_lines", idx)}
      />

      <TextLineListCard
        title="Tiêu đề chính"
        lines={header.title_lines || []}
        placeholderPrefix="Tiêu đề"
        defaultStyle={{
          font_name: "Times New Roman",
          font_size_pt: 13,
          bold: true,
          alignment: "CENTER",
        }}
        onAddLine={() =>
          handleAddLine("title_lines", {
            font_name: "Times New Roman",
            font_size_pt: 13,
            bold: true,
            alignment: "CENTER",
          })
        }
        onUpdateText={(idx, text) => handleUpdateText("title_lines", idx, text)}
        onUpdateStyle={(idx, k, v) => handleUpdateStyle("title_lines", idx, k, v)}
        onRemoveLine={(idx) => handleRemoveLine("title_lines", idx)}
      />

      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[13px] font-semibold text-[#1f2937]">
            Khung số Phụ lục góc trên phải
          </span>
          <div className="flex items-center gap-2">
            <span className="text-[12px] text-[#6b7280]">Hiển thị khung</span>
            <Switch
              size="small"
              checked={header.show_appendix_box !== false}
              onChange={(checked) =>
                setHeader((prev) => ({
                  ...prev,
                  show_appendix_box: checked,
                  appendix_text: checked ? prev.appendix_text || "" : "",
                }))
              }
            />
          </div>
        </div>
        {header.show_appendix_box !== false && (
          <div className="flex gap-2 items-center">
            <Input
              value={header.appendix_text || ""}
              onChange={(e) =>
                setHeader((prev) => ({ ...prev, appendix_text: e.target.value }))
              }
              placeholder="VD: Phụ lục 1 - Mẫu chuẩn 2026 (Để trống nếu ẩn)"
              className="flex-1 h-9 rounded-[8px] text-[13px] border-[#e2e8f0]"
            />
            <TypographyPopover
              title="Định dạng phụ lục"
              style={header.appendix_style || {}}
              defaultStyle={{ italic: true, font_size_pt: 11, alignment: "RIGHT" }}
              onUpdate={updateAppendixStyle}
            />
          </div>
        )}
      </div>

      <div className="pt-4 border-t border-[#e2e8f0] flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <span className="text-[13px] font-semibold text-[#1f2937]">
            Biểu trưng đơn vị
          </span>
          <Tooltip title={logoAlignHint} placement="left">
            <button
              type="button"
              aria-label="Hướng dẫn vị trí biểu trưng"
              className="inline-flex items-center justify-center w-5 h-5 rounded-full border border-[#cbd5e1] bg-white text-[#64748b] hover:text-[#1890ff] hover:border-[#1890ff] cursor-pointer transition-colors"
            >
              <QuestionCircleOutlined className="text-[12px]" />
            </button>
          </Tooltip>
        </div>

        <div className="flex items-center gap-3">
          {header.logo_url ? (
            <div className="flex items-center gap-3 px-3 py-2 bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px]">
              <img
                src={getMediaUrl(header.logo_url)}
                alt="Biểu trưng đơn vị"
                style={{ maxHeight: 48, maxWidth: 110, objectFit: "contain" }}
              />
              <Popconfirm
                title="Xóa biểu trưng này?"
                onConfirm={onDeleteLogo}
                okText="Xóa"
                cancelText="Hủy"
              >
                <Button
                  danger
                  type="text"
                  size="small"
                  icon={<DeleteOutlined />}
                  className="hover:bg-red-50 font-medium"
                >
                  Xóa
                </Button>
              </Popconfirm>
            </div>
          ) : (
            <Upload
              beforeUpload={onUploadLogo}
              showUploadList={false}
              accept="image/*"
            >
              <Button
                icon={<UploadOutlined />}
                loading={uploadingLogo}
                className="h-9 rounded-[8px] font-medium"
              >
                Tải lên ảnh biểu trưng (tối đa 5MB)
              </Button>
            </Upload>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Độ rộng biểu trưng (pt)
            </label>
            <InputNumber
              className="w-full rounded-[8px]"
              min={20}
              max={300}
              value={header.logo_width_pt || 80}
              onChange={(val) =>
                setHeader((prev) => ({ ...prev, logo_width_pt: val || 80 }))
              }
            />
          </div>
          <div>
            <label className="text-[12px] font-medium text-[#6b7280] block mb-1">
              Căn lề biểu trưng
            </label>
            <div className="grid grid-cols-3 gap-2 w-full">
              {LOGO_ALIGN_OPTIONS.map((opt) => {
                const isSelected = (header.logo_alignment || "LEFT") === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() =>
                      setHeader((prev) => ({ ...prev, logo_alignment: opt.value }))
                    }
                    className={`py-1.5 text-[13px] rounded-[8px] transition-colors text-center cursor-pointer select-none ${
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
        </div>
      </div>
    </div>
  );
};

export default HeaderFormTab;
