import React from "react";

const STATUS_STYLE_MAP = {
  approved: {
    label: "Đã phê duyệt",
    className: "bg-green-50 text-green-600 border-green-500",
  },
  published: {
    label: "Đã ban hành",
    className: "bg-green-50 text-green-600 border-green-500",
  },
  pending: {
    label: "Chờ phê duyệt",
    className: "bg-amber-50 text-amber-600 border-amber-500",
  },
  submitted: {
    label: "Chờ phê duyệt",
    className: "bg-amber-50 text-amber-600 border-amber-500",
  },
  draft: {
    label: "Bản nháp",
    className: "bg-slate-100 text-gray-600 border-slate-300",
  },
  rejected: {
    label: "Yêu cầu chỉnh sửa",
    className: "bg-red-50 text-red-500 border-red-400",
  },
};

/**
 * Thẻ trạng thái đồng bộ theo ManageSyllabus Design Tokens (Approved / Published / Pending / Draft).
 */
const StatusTag = ({ status = "draft", label, className = "" }) => {
  const key = String(status || "draft").trim().toLowerCase();
  const preset = STATUS_STYLE_MAP[key] || STATUS_STYLE_MAP.draft;
  const text = label || preset.label;

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[12px] font-medium border whitespace-nowrap ${preset.className} ${className}`}
    >
      {text}
    </span>
  );
};

export default StatusTag;
