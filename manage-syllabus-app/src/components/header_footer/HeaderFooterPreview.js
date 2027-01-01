import React, {useState, useEffect} from "react";
import {Tag} from "antd";
import {
  EyeOutlined,
  FileTextOutlined,
  BankOutlined,
  EditOutlined,
} from "@ant-design/icons";
import {getMediaUrl} from "./config/headerFooterDefaults";

const buildInlineStyle = (
  style = {},
  defaultAlign = "CENTER",
  defaultSize = 12,
) => {
  const align = (style.alignment || defaultAlign).toLowerCase();
  return {
    fontFamily: style.font_name || "Times New Roman, serif",
    fontSize: `${style.font_size_pt || defaultSize}pt`,
    fontWeight: style.bold ? "bold" : "normal",
    fontStyle: style.italic ? "italic" : "normal",
    textDecoration: style.underline ? "underline" : "none",
    textAlign: align === "justify" ? "justify" : align,
    color: style.color || "#000000",
    marginTop: `${style.space_before_pt ?? 0}pt`,
    marginBottom: `${style.space_after_pt ?? 2}pt`,
    lineHeight: style.line_spacing ? style.line_spacing : 1.25,
  };
};

const formatPreviewDate = (rawText) => {
  if (!rawText) {
    return {
      text: "Thành phố Hồ Chí Minh, ngày ... tháng ... năm 202...",
      hasMacro: false,
    };
  }
  const now = new Date();
  const dd = String(now.getDate()).padStart(2, "0");
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const yyyy = String(now.getFullYear());

  let result = rawText;
  const macroMap = {
    "{DD}": dd,
    "{MM}": mm,
    "{YYYY}": yyyy,
    "{dd}": dd,
    "{mm}": mm,
    "{yyyy}": yyyy,
    "{day}": dd,
    "{month}": mm,
    "{year}": yyyy,
  };

  let hasMacro = false;
  for (const [k, v] of Object.entries(macroMap)) {
    if (result.includes(k)) {
      result = result.split(k).join(v);
      hasMacro = true;
    }
  }

  if (!hasMacro) {
    const wordReplaced = result
      .replace(/\bDD\b/g, dd)
      .replace(/\bMM\b/g, mm)
      .replace(/\bYYYY\b/g, yyyy);
    if (wordReplaced !== result) {
      result = wordReplaced;
      hasMacro = true;
    }
  }

  return {text: result, hasMacro};
};

const HeaderFooterPreview = ({
  header,
  footer,
  activeTab = "header",
  activeColIdx = 0,
  onSelectColIdx,
}) => {
  const [viewMode, setViewMode] = useState(activeTab || "header");

  useEffect(() => {
    if (activeTab === "header" || activeTab === "footer") {
      setViewMode(activeTab);
    }
  }, [activeTab]);

  const showHeader = viewMode === "all" || viewMode === "header";
  const showFooter = viewMode === "all" || viewMode === "footer";
  const showBody = viewMode === "all";

  const renderHeaderContent = () => {
    const logoAlign = (header.logo_alignment || "LEFT").toUpperCase();
    const logoWidthPt = Number(header.logo_width_pt) || 80;

    const logoElement = header.logo_url ? (
      <img
        src={getMediaUrl(header.logo_url)}
        alt="Biểu trưng"
        style={{
          width: `${logoWidthPt}pt`,
          maxWidth: 160,
          height: "auto",
          display: "inline-block",
        }}
      />
    ) : null;

    return (
      <div className="w-full">
        {header.show_appendix_box !== false && header.appendix_text && (
          <div className="flex justify-end mb-2">
            <div
              className="border border-black px-2.5 py-0.5 inline-block text-right"
              style={buildInlineStyle(header.appendix_style, "RIGHT", 11)}
            >
              {header.appendix_text}
            </div>
          </div>
        )}

        {logoAlign === "CENTER" ? (
          <div className="mb-2">
            {logoElement && (
              <div className="text-center mb-2.5">{logoElement}</div>
            )}
            <div className="text-center">
              {(header.main_lines || []).map((line, idx) => (
                <p
                  key={line.id || idx}
                  style={buildInlineStyle(line.style, "CENTER", 12)}
                >
                  {line.text || "\u00A0"}
                </p>
              ))}
            </div>
          </div>
        ) : logoAlign === "RIGHT" ? (
          <div className="flex items-center gap-4 mb-2 flex-row-reverse">
            {logoElement && (
              <div style={{flexShrink: 0, textAlign: "right"}}>
                {logoElement}
              </div>
            )}
            <div className="flex-1 min-w-0 text-center">
              {(header.main_lines || []).map((line, idx) => (
                <p
                  key={line.id || idx}
                  style={buildInlineStyle(line.style, "CENTER", 12)}
                >
                  {line.text || "\u00A0"}
                </p>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-4 mb-2">
            {logoElement && (
              <div style={{flexShrink: 0, textAlign: "left"}}>
                {logoElement}
              </div>
            )}
            <div className="flex-1 min-w-0 text-center">
              {(header.main_lines || []).map((line, idx) => (
                <p
                  key={line.id || idx}
                  style={buildInlineStyle(line.style, "CENTER", 12)}
                >
                  {line.text || "\u00A0"}
                </p>
              ))}
            </div>
          </div>
        )}

        {header.divider_line?.enabled && (
          <div
            style={{
              borderTop: `${Math.max(0.5, Number(header.divider_line.size_pt) || 0.5)}pt solid #${String(header.divider_line.color || "000000").replace(/^#/, "")}`,
              width: `${Math.min(100, Math.max(10, Number(header.divider_line.width_percent) || 38))}%`,
              marginTop: `${Number(header.divider_line.space_before_pt ?? 2)}pt`,
              marginBottom: `${Number(header.divider_line.space_after_pt ?? 12)}pt`,
              marginLeft: "auto",
              marginRight: "auto",
            }}
          />
        )}

        <div
          className="text-center"
          style={{
            marginTop: header.divider_line?.enabled ? 0 : "12pt",
            marginBottom: "8pt",
          }}
        >
          {(header.title_lines || []).map((line, idx) => (
            <p
              key={line.id || idx}
              style={buildInlineStyle(line.style, "CENTER", 13)}
            >
              {line.text || "\u00A0"}
            </p>
          ))}
        </div>
      </div>
    );
  };

  const renderFooterContent = () => {
    const dateLine = footer.date_line || {};
    const columns = footer.signature_table?.columns || [];
    const borderStyle =
      footer.signature_table?.border_style || footer.signature_border_style || "dashed";
    const cellBorder =
      borderStyle === "none"
        ? "1px solid transparent"
        : borderStyle === "solid"
          ? "1px solid #000000"
          : "1px dashed #cbd5e1";
    const formattedDate = formatPreviewDate(dateLine.text);

    return (
      <div className="w-full mt-4">
        <div className="mb-3 text-right">
          <p style={buildInlineStyle(dateLine.style, "RIGHT", 12)}>
            {formattedDate.text || "\u00A0"}
          </p>
        </div>

        <table
          style={{
            width: "100%",
            marginTop: "12pt",
            borderCollapse: "collapse",
          }}
        >
          <tbody>
            <tr>
              {columns.map((col, idx) => {
                const isFocused = activeColIdx === idx;
                return (
                  <td
                    key={idx}
                    onClick={() => onSelectColIdx && onSelectColIdx(idx)}
                    style={{
                      textAlign: "center",
                      border: isFocused ? "2px solid #3b82f6" : cellBorder,
                      backgroundColor: isFocused ? "#f8fafc" : "transparent",
                      padding: "8px 6px",
                      verticalAlign: "top",
                      width: `${100 / Math.max(columns.length, 1)}%`,
                      cursor: onSelectColIdx ? "pointer" : "default",
                      transition: "all 0.2s ease",
                      borderRadius: isFocused ? "4px" : "0px",
                    }}
                  >
                    {(col.title_lines || []).map((tl, tIdx) => (
                      <p
                        key={tIdx}
                        style={buildInlineStyle(tl.style, "CENTER", 12)}
                      >
                        {tl.text || "\u00A0"}
                      </p>
                    ))}

                    {col.subtitle && (
                      <p
                        style={{
                          fontFamily: "Times New Roman, serif",
                          fontStyle: "italic",
                          fontSize: "10.5pt",
                          margin: "2px 0",
                          color: "#475569",
                        }}
                      >
                        {col.subtitle}
                      </p>
                    )}

                    <div
                      style={{
                        height: "56px",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      <span
                        style={{
                          fontFamily: "Times New Roman, serif",
                          fontSize: "10pt",
                          fontStyle: "italic",
                          color: "#94a3b8",
                        }}
                      >
                        [ Chữ ký ]
                      </span>
                    </div>

                    <p style={buildInlineStyle(col.name_style, "CENTER", 12)}>
                      {col.name || "\u00A0"}
                    </p>
                  </td>
                );
              })}
            </tr>
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <div className="h-full flex flex-col">
      <div className="flex flex-wrap justify-between items-center gap-2 mb-3 pb-2 border-b border-gray-200">
        <div className="flex items-center gap-2">
          <EyeOutlined className="text-blue-600" />
          <span className="text-xs font-bold text-gray-700 uppercase tracking-wide">
            Bản xem trước văn bản
          </span>
          <Tag color="blue">
            {viewMode === "all"
              ? "Mẫu A4 toàn trang"
              : viewMode === "header"
                ? "Phần đầu trang"
                : "Phần chân trang"}
          </Tag>
        </div>

        <div className="flex items-center gap-2">
          {[
            {key: "header", label: "Đầu trang", icon: <BankOutlined />},
            {key: "footer", label: "Chân trang", icon: <EditOutlined />},
            {key: "all", label: "Toàn bộ trang", icon: <FileTextOutlined />},
          ].map((tab) => {
            const isActive = viewMode === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setViewMode(tab.key)}
                className={`px-3 py-1.5 text-[13px] rounded-[8px] transition-colors flex items-center gap-1.5 cursor-pointer select-none ${
                  isActive
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto pr-1 flex justify-center items-start bg-slate-100/80 p-4 rounded-lg">
        <div
          className={`w-full max-w-[580px] bg-white shadow-md border border-gray-200 rounded p-6 font-serif text-black transition-all ${
            viewMode === "all"
              ? "min-h-[640px] flex flex-col justify-between"
              : "h-auto"
          }`}
        >
          {showHeader && footer?.page_number?.enabled !== false && footer?.page_number?.position === "header" && (
            <div
              className="text-[11px] text-gray-500 mb-2"
              style={{
                textAlign: footer.page_number.alignment || "center",
                fontFamily: "Times New Roman, serif",
              }}
            >
              {footer.page_number.format === "plain" ? "2" : "Trang 2 / 5"}
              {footer.page_number.hide_on_first_page ? " (ẩn trang 1)" : ""}
            </div>
          )}

          {showHeader && renderHeaderContent()}

          {showBody && (
            <div className="my-6 py-5 px-4 bg-slate-50/70 border border-dashed border-slate-300 rounded text-center select-none">
              <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide font-sans">
                Nội dung Đề cương chi tiết môn học
              </div>
              <div className="text-[11px] text-slate-400 italic font-sans mt-1">
                (Mục 1 đến Mục 10: Thông tin chung, Chuẩn đầu ra, Đánh giá, Lịch
                trình giảng dạy...)
              </div>
            </div>
          )}

          {showFooter && renderFooterContent()}

          {showFooter && footer?.page_number?.enabled !== false && (footer?.page_number?.position || "footer") === "footer" && (
            <div
              className="text-[11px] text-gray-500 mt-4 pt-2 border-t border-dashed border-gray-200"
              style={{
                textAlign: footer.page_number?.alignment || "center",
                fontFamily: "Times New Roman, serif",
              }}
            >
              {footer.page_number?.format === "plain" ? "2" : "Trang 2 / 5"}
              {footer.page_number?.hide_on_first_page ? " (ẩn trang 1)" : ""}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default HeaderFooterPreview;
