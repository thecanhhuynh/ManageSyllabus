import React, {useState, useRef} from "react";
import {Input, Button, Tooltip, Radio, Switch} from "antd";
import {PlusOutlined, QuestionCircleOutlined} from "@ant-design/icons";
import TypographyPopover from "../shared/TypographyPopover";
import SignatureColumnCard from "../shared/SignatureColumnCard";
import {validateDateLine} from "../config/headerFooterValidator";
import {DangerAlert} from "../../common";

const hasToken = (text, tokenKey) => {
  if (!text) return false;
  const pattern = new RegExp(`\\{${tokenKey}\\}|\\b${tokenKey}\\b`, "i");
  return pattern.test(text);
};

const getDropCharIndex = (inputEl, clientX) => {
  if (!inputEl) return null;
  const rect = inputEl.getBoundingClientRect();
  const style = window.getComputedStyle(inputEl);
  const paddingLeft = parseFloat(style.paddingLeft) || 0;
  const relativeX = clientX - rect.left - paddingLeft + inputEl.scrollLeft;

  if (relativeX <= 0) return 0;
  const text = inputEl.value || "";
  if (!text) return 0;

  try {
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    if (!ctx) return text.length;

    ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    let bestIdx = text.length;
    let minDiff = Infinity;

    for (let i = 0; i <= text.length; i++) {
      const w = ctx.measureText(text.slice(0, i)).width;
      const diff = Math.abs(w - relativeX);
      if (diff < minDiff) {
        minDiff = diff;
        bestIdx = i;
      }
    }
    return bestIdx;
  } catch (err) {
    return text.length;
  }
};

const FooterFormTab = ({
  footer,
  setFooter,
  activeColIdx = 0,
  setActiveColIdx,
}) => {
  const [internalColIdx, setInternalColIdx] = useState(0);
  const inputRef = useRef(null);
  const caretPosRef = useRef(null);

  const currentColIdx = setActiveColIdx ? activeColIdx : internalColIdx;
  const setColIdx = setActiveColIdx || setInternalColIdx;

  const dateLine = footer.date_line || {};
  const columns = footer.signature_table?.columns || [];
  const sigBorderStyle =
    footer.signature_table?.border_style || footer.signature_border_style || "dashed";
  const pageNumber = {
    enabled: true,
    position: "footer",
    alignment: "center",
    format: "page_of_total",
    hide_on_first_page: false,
    ...(footer.page_number || {}),
  };

  const updateSigBorderStyle = (borderStyle) => {
    setFooter((prev) => ({
      ...prev,
      signature_border_style: borderStyle,
      signature_table: {
        ...(prev.signature_table || {}),
        border_style: borderStyle,
      },
    }));
  };

  const updatePageNumber = (key, val) => {
    setFooter((prev) => ({
      ...prev,
      page_number: {
        enabled: true,
        position: "footer",
        alignment: "center",
        format: "page_of_total",
        hide_on_first_page: false,
        ...(prev.page_number || {}),
        [key]: val,
      },
    }));
  };
  const safeColIdx = Math.min(
    Math.max(currentColIdx, 0),
    Math.max(columns.length - 1, 0),
  );

  const currentText = dateLine.text || "";
  const hasDD = hasToken(currentText, "DD");
  const hasMM = hasToken(currentText, "MM");
  const hasYYYY = hasToken(currentText, "YYYY");
  const validation = validateDateLine(currentText);

  const getInputElement = () => {
    if (!inputRef.current) return null;
    return inputRef.current.input || inputRef.current;
  };

  const updateDateLineText = (text) => {
    setFooter((prev) => ({
      ...prev,
      date_line: {...(prev.date_line || {}), text},
    }));
  };

  const handleUpdateCaret = () => {
    const el = getInputElement();
    if (el && typeof el.selectionStart === "number") {
      caretPosRef.current = el.selectionStart;
    }
  };

  const insertTokenAt = (token, pos) => {
    const safePos =
      typeof pos === "number" && pos >= 0
        ? Math.min(pos, currentText.length)
        : currentText.length;
    const before = currentText.slice(0, safePos);
    const after = currentText.slice(safePos);

    const needLeading =
      before.length > 0 && !/\s$/.test(before) && !/[({[/,]$/.test(before);
    const needTrailing =
      after.length > 0 && !/^\s/.test(after) && !/^[)}/,\].]/.test(after);

    const inserted = `${needLeading ? " " : ""}${token}${needTrailing ? " " : ""}`;
    const newText = `${before}${inserted}${after}`;
    updateDateLineText(newText);

    const newCursor = safePos + inserted.length;
    caretPosRef.current = newCursor;

    setTimeout(() => {
      const el = getInputElement();
      if (!el) return;
      el.focus();
      el.setSelectionRange(newCursor, newCursor);
    }, 0);
  };

  const handleDragStart = (e, tokenKey) => {
    e.dataTransfer.setData("text/plain", `{${tokenKey}}`);
    e.dataTransfer.effectAllowed = "copy";
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const token = e.dataTransfer.getData("text/plain");
    if (!token) return;

    const el = getInputElement();
    let dropPos = getDropCharIndex(el, e.clientX);

    if (dropPos === null && el && typeof el.selectionStart === "number") {
      dropPos = el.selectionStart;
    }

    if (dropPos === null) {
      dropPos =
        caretPosRef.current !== null ? caretPosRef.current : currentText.length;
    }

    insertTokenAt(token, dropPos);
  };

  const handleLabelClick = (tokenKey) => {
    const pos =
      caretPosRef.current !== null ? caretPosRef.current : currentText.length;
    insertTokenAt(`{${tokenKey}}`, pos);
  };

  const removeToken = (tokenKey) => {
    const pattern = new RegExp(`\\s*\\{?${tokenKey}\\}?\\s*`, "i");
    const updated = currentText
      .replace(pattern, " ")
      .replace(/\s{2,}/g, " ")
      .trim();
    updateDateLineText(updated);
    caretPosRef.current = Math.min(caretPosRef.current || 0, updated.length);
  };

  const updateDateLineStyle = (key, val) => {
    setFooter((prev) => ({
      ...prev,
      date_line: {
        ...(prev.date_line || {}),
        style: {
          ...((prev.date_line && prev.date_line.style) || {}),
          [key]: val,
        },
      },
    }));
  };

  const updateColumns = (updater) => {
    setFooter((prev) => ({
      ...prev,
      signature_table: {
        ...(prev.signature_table || {}),
        columns: updater(prev.signature_table?.columns || []),
      },
    }));
  };

  const updateColTitle = (colIdx, titleIdx, text) => {
    updateColumns((cols) => {
      const next = [...cols];
      const tLines = [...(next[colIdx]?.title_lines || [])];
      tLines[titleIdx] = {...(tLines[titleIdx] || {}), text};
      next[colIdx] = {...next[colIdx], title_lines: tLines};
      return next;
    });
  };

  const updateColTitleStyle = (colIdx, titleIdx, key, val) => {
    updateColumns((cols) => {
      const next = [...cols];
      const tLines = [...(next[colIdx]?.title_lines || [])];
      const prevStyle = tLines[titleIdx]?.style || {};
      tLines[titleIdx] = {
        ...(tLines[titleIdx] || {}),
        style: {...prevStyle, [key]: val},
      };
      next[colIdx] = {...next[colIdx], title_lines: tLines};
      return next;
    });
  };

  const updateColSubtitle = (colIdx, subtitle) => {
    updateColumns((cols) => {
      const next = [...cols];
      next[colIdx] = {...next[colIdx], subtitle};
      return next;
    });
  };

  const updateColName = (colIdx, name) => {
    updateColumns((cols) => {
      const next = [...cols];
      next[colIdx] = {...next[colIdx], name};
      return next;
    });
  };

  const updateColNameStyle = (colIdx, key, val) => {
    updateColumns((cols) => {
      const next = [...cols];
      const prevStyle = next[colIdx]?.name_style || {};
      next[colIdx] = {...next[colIdx], name_style: {...prevStyle, [key]: val}};
      return next;
    });
  };

  const addSigColumn = () => {
    updateColumns((cols) => {
      const newCols = [
        ...cols,
        {
          role_key: "custom",
          title_lines: [
            {
              text: "CHỨC DANH / VỊ TRÍ",
              style: {bold: true, font_size_pt: 12, alignment: "CENTER"},
            },
            {
              text: "TITLE",
              style: {bold: true, font_size_pt: 12, alignment: "CENTER"},
            },
          ],
          subtitle: "(Ký và ghi rõ họ tên)",
          name: "Họ và tên người ký",
          name_style: {bold: true, font_size_pt: 12, alignment: "CENTER"},
        },
      ];
      setColIdx(newCols.length - 1);
      return newCols;
    });
  };

  const removeSigColumn = (colIdx) => {
    updateColumns((cols) => {
      const next = cols.filter((_, i) => i !== colIdx);
      if (safeColIdx >= next.length) {
        setColIdx(Math.max(next.length - 1, 0));
      }
      return next;
    });
  };

  const renderTag = (tokenKey, isUsed) => {
    if (isUsed) {
      return (
        <Tooltip
          key={tokenKey}
          title={`Mốc [ ${tokenKey} ] đã chèn. Rê chuột vào × để gỡ`}
        >
          <span className="group relative inline-flex items-center gap-1 px-2 py-0.5 text-xs font-mono font-medium rounded border border-blue-200 bg-blue-50 text-blue-700 select-none shadow-2xs transition-all whitespace-nowrap shrink-0">
            <span className="whitespace-nowrap">[ {tokenKey} ]</span>
            <Tooltip title={`Gỡ mốc [ ${tokenKey} ]`}>
              <button
                type="button"
                onClick={() => removeToken(tokenKey)}
                className="w-3.5 h-3.5 shrink-0 flex items-center justify-center rounded-full hover:bg-red-100 hover:text-red-600 text-gray-400 opacity-60 group-hover:opacity-100 transition-all cursor-pointer border-none bg-transparent p-0 text-[11px] leading-none"
              >
                ×
              </button>
            </Tooltip>
          </span>
        </Tooltip>
      );
    }

    return (
      <Tooltip
        key={tokenKey}
        title={`Kéo hoặc nhấp để chèn mốc [ ${tokenKey} ] vào vị trí con trỏ`}
      >
        <div
          draggable
          onDragStart={(e) => handleDragStart(e, tokenKey)}
          onClick={() => handleLabelClick(tokenKey)}
          className="px-2 py-0.5 text-xs font-mono font-medium rounded border border-blue-300 bg-blue-50 text-blue-600 select-none inline-flex items-center justify-center cursor-grab active:cursor-grabbing hover:bg-blue-100 hover:border-blue-400 shadow-2xs transition-all whitespace-nowrap shrink-0"
        >
          [ {tokenKey} ]
        </div>
      </Tooltip>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 shrink-0">
            <label className="text-[13px] font-semibold text-[#1f2937] whitespace-nowrap">
              Ngày tháng ban hành
            </label>
            <Tooltip title="Nhấp hoặc kéo thả các mốc [DD], [MM], [YYYY] vào ô nhập để tự động điền ngày phê duyệt khi xuất bản Word.">
              <QuestionCircleOutlined className="text-[#9ca3af] hover:text-[#1890ff] text-[13px] cursor-help" />
            </Tooltip>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            {renderTag("DD", hasDD)}
            {renderTag("MM", hasMM)}
            {renderTag("YYYY", hasYYYY)}
          </div>
        </div>

        <div className="flex gap-2 items-center">
          <Input
            ref={inputRef}
            value={dateLine.text || ""}
            status={!validation.isValid ? "error" : ""}
            onChange={(e) => updateDateLineText(e.target.value)}
            onSelect={handleUpdateCaret}
            onClick={handleUpdateCaret}
            onKeyUp={handleUpdateCaret}
            onDragOver={handleDragOver}
            onDrop={handleDrop}
            placeholder="VD: TP. Hồ Chí Minh, ngày {DD} tháng {MM} năm {YYYY}"
            className="flex-1 h-9 rounded-[8px] text-[13px]"
          />
          <TypographyPopover
            title="Định dạng dòng ngày tháng"
            style={dateLine.style || {}}
            defaultStyle={{italic: true, font_size_pt: 12, alignment: "RIGHT"}}
            onUpdate={updateDateLineStyle}
          />
        </div>
        {!validation.isValid && (
          <DangerAlert compact message={validation.error} />
        )}
      </div>

      <div className="flex flex-col gap-2.5 pt-3 border-t border-[#e2e8f0]">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[13px] font-semibold text-[#1f2937]">
            {`Khối chữ ký cuối trang`}
          </span>
          {columns.length < 4 && (
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={addSigColumn}
              className="rounded-[6px] text-[12px] font-medium text-[#1890ff] border-[#91caff] hover:border-[#1890ff]"
            >
              Thêm cột
            </Button>
          )}
        </div>

        <div className="flex items-center justify-between gap-2 bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] px-3 py-2">
          <span className="text-[12px] font-medium text-[#374151]">
            Viền khung chữ ký:
          </span>
          <Radio.Group
            size="small"
            value={sigBorderStyle}
            onChange={(e) => updateSigBorderStyle(e.target.value)}
          >
            <Radio.Button value="none">Không viền</Radio.Button>
            <Radio.Button value="dashed">Nét đứt</Radio.Button>
            <Radio.Button value="solid">Nét liền</Radio.Button>
          </Radio.Group>
        </div>

        <div className="flex flex-col gap-2.5">
          {columns.map((col, cIdx) => (
            <SignatureColumnCard
              key={cIdx}
              col={col}
              cIdx={cIdx}
              isActive={safeColIdx === cIdx}
              onSelect={() => setColIdx(cIdx)}
              canDelete={columns.length > 1}
              onUpdateTitle={updateColTitle}
              onUpdateTitleStyle={updateColTitleStyle}
              onUpdateSubtitle={updateColSubtitle}
              onUpdateName={updateColName}
              onUpdateNameStyle={updateColNameStyle}
              onDeleteColumn={removeSigColumn}
            />
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-2.5 pt-3 border-t border-[#e2e8f0]">
        <div className="flex items-center justify-between">
          <span className="text-[13px] font-semibold text-[#1f2937]">
            Đánh số trang
          </span>
          <Switch
            size="small"
            checked={pageNumber.enabled !== false}
            onChange={(checked) => updatePageNumber("enabled", checked)}
          />
        </div>

        {pageNumber.enabled !== false && (
          <div className="flex flex-col gap-2.5 bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">Vị trí:</span>
              <Radio.Group
                size="small"
                value={pageNumber.position}
                onChange={(e) => updatePageNumber("position", e.target.value)}
              >
                <Radio.Button value="header">Đầu trang</Radio.Button>
                <Radio.Button value="footer">Cuối trang</Radio.Button>
              </Radio.Group>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">Căn lề:</span>
              <Radio.Group
                size="small"
                value={pageNumber.alignment}
                onChange={(e) => updatePageNumber("alignment", e.target.value)}
              >
                <Radio.Button value="left">Trái</Radio.Button>
                <Radio.Button value="center">Giữa</Radio.Button>
                <Radio.Button value="right">Phải</Radio.Button>
              </Radio.Group>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">Kiểu hiển thị:</span>
              <Radio.Group
                size="small"
                value={pageNumber.format}
                onChange={(e) => updatePageNumber("format", e.target.value)}
              >
                <Radio.Button value="plain">Chỉ hiện số trang (2)</Radio.Button>
                <Radio.Button value="page_of_total">Hiện tổng trang (Trang 2/5)</Radio.Button>
              </Radio.Group>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[12px] text-[#374151]">
                Ẩn số trang ở trang đầu tiên
              </span>
              <Switch
                size="small"
                checked={Boolean(pageNumber.hide_on_first_page)}
                onChange={(checked) =>
                  updatePageNumber("hide_on_first_page", checked)
                }
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default FooterFormTab;
