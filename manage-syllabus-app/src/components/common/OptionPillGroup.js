import React from "react";

const GRID_CLASS_MAP = {
  2: "grid grid-cols-2 gap-1.5 w-full",
  3: "grid grid-cols-3 gap-1.5 w-full",
  4: "grid grid-cols-4 gap-1.5 w-full",
};

const SIZE_CLASS_MAP = {
  sm: "py-1 px-2.5 text-[12px]",
  md: "py-1.5 px-3 text-[13px]",
};

const OptionPillGroup = ({
  options = [],
  value,
  onChange,
  columns = 0,
  size = "sm",
  className = "",
}) => {
  const containerClass =
    GRID_CLASS_MAP[columns] || "inline-flex flex-wrap items-center gap-1.5";
  const sizeClass = SIZE_CLASS_MAP[size] || SIZE_CLASS_MAP.sm;

  return (
    <div className={`${containerClass} ${className}`.trim()} role="radiogroup">
      {options.map((opt) => {
        const isSelected = value === opt.value;
        return (
          <button
            key={String(opt.value)}
            type="button"
            role="radio"
            aria-checked={isSelected}
            title={opt.title}
            onClick={() => onChange?.(opt.value)}
            className={`${sizeClass} rounded-[7px] transition-colors text-center cursor-pointer select-none whitespace-nowrap ${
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
  );
};

export default OptionPillGroup;
