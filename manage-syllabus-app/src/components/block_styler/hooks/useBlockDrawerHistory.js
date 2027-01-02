import { useState, useEffect, useMemo, useCallback, useRef } from "react";
import useHistoryStack from "../../../hooks/useHistoryStack";
import {
  DEFAULT_COLUMN_WIDTH_FORMULAS,
  DEFAULT_SCHEDULE_ACTIVITIES,
  TEACHING_SESSIONS_CODE,
  buildScheduleDefaultWidthFormula,
} from "../config/blockStyleConstants";

const resolveInitialActivities = (cfg, resolvedCode) => {
  const isSchedule = resolvedCode === TEACHING_SESSIONS_CODE;
  if (!isSchedule) return [];
  const saved = cfg?.activity_types;
  if (Array.isArray(saved) && saved.length > 0) {
    return saved.map((a) => ({ ...a }));
  }
  return DEFAULT_SCHEDULE_ACTIVITIES.map((a) => ({ ...a }));
};

const areActivityListsEqual = (listA = [], listB = []) => {
  if (listA.length !== listB.length) return false;
  return listA.every(
    (item, idx) =>
      String(item?.id ?? "") === String(listB[idx]?.id ?? "") &&
      String(item?.name || "").trim() === String(listB[idx]?.name || "").trim(),
  );
};

export const areObjectsEqual = (a, b) => {
  if (a === b) return true;
  if (!a && !b) return true;
  if (!a || !b) return false;
  const cleanA = Object.fromEntries(
    Object.entries(a).filter(([_, v]) => v !== undefined && v !== null && v !== "")
  );
  const cleanB = Object.fromEntries(
    Object.entries(b).filter(([_, v]) => v !== undefined && v !== null && v !== "")
  );
  const keysA = Object.keys(cleanA);
  const keysB = Object.keys(cleanB);
  if (keysA.length !== keysB.length) return false;
  return keysA.every((k) => cleanA[k] === cleanB[k]);
};

const SELECTION_DISPLAY_TYPES = new Set([
  "INLINE_TEXT",
  "CHECKBOX_HORIZONTAL",
  "CHECKBOX_GRID_2COL",
]);

const STANDARD_DISPLAY_TYPES = new Set(["TABLE", "TEXT"]);

export const resolveNormalizedDisplayType = (block) => {
  const isSelection = block?.block_type === "selection";
  const raw = String((block?.config || {}).display_type || "").trim().toUpperCase();
  if (isSelection) {
    return SELECTION_DISPLAY_TYPES.has(raw) ? raw : "INLINE_TEXT";
  }
  return STANDARD_DISPLAY_TYPES.has(raw) ? raw : "TABLE";
};

const ADVANCED_CONFIG_KEYS = [
  "checked_symbol",
  "unchecked_symbol",
  "checkbox_gap_pt",
  "numbering_mode",
  "indent_left",
  "list_indent_pt",
  "prevent_row_split",
  "repeat_table_header",
  "table_header_bold",
  "intro_text",
  "matrix_column_widths",
  "group_italic",
];

const extractAdvancedConfig = (cfg = {}) => {
  const result = {};
  ADVANCED_CONFIG_KEYS.forEach((key) => {
    if (cfg[key] !== undefined) {
      result[key] = cfg[key];
    }
  });
  return result;
};

export const useBlockDrawerHistory = ({
  block,
  blockLayout,
  customColumns,
  isOpen,
  tableCode,
  isDisplayTypeSupported,
}) => {
  const [titleStyle, setTitleStyle] = useState({});
  const [contentStyle, setContentStyle] = useState({});
  const [displayType, setDisplayType] = useState("TABLE");
  const [textFormat, setTextFormat] = useState("INLINE");
  const [listBullet, setListBullet] = useState("bullet");
  const [columnOverrides, setColumnOverrides] = useState({});
  const [columnWidthFormula, setColumnWidthFormula] = useState("");
  const [cellAlignments, setCellAlignments] = useState({});
  const [tableLabelOverrides, setTableLabelOverrides] = useState({});
  const [draftCustomColumns, setDraftCustomColumns] = useState([]);
  const [draftActivityTypes, setDraftActivityTypes] = useState([]);
  const [pageOrientation, setPageOrientation] = useState("auto");
  const [advancedConfig, setAdvancedConfig] = useState({});

  const { pushSnapshot, undo, redo, reset, canUndo, canRedo } = useHistoryStack(40);
  const isRestoringRef = useRef(false);
  const isInitializedRef = useRef(false);
  const initializedBlockKeyRef = useRef(null);

  const getCurrentSnapshot = useCallback(() => ({
    titleStyle: { ...titleStyle },
    contentStyle: { ...contentStyle },
    displayType,
    textFormat,
    listBullet,
    columnWidthFormula: columnWidthFormula || "",
    cellAlignments: { ...cellAlignments },
    columnOverrides: { ...columnOverrides },
    tableLabelOverrides: { ...tableLabelOverrides },
    draftCustomColumns: [...draftCustomColumns],
    draftActivityTypes: draftActivityTypes.map((a) => ({ ...a })),
    pageOrientation,
    advancedConfig: { ...advancedConfig },
  }), [
    titleStyle,
    contentStyle,
    displayType,
    textFormat,
    listBullet,
    columnWidthFormula,
    cellAlignments,
    columnOverrides,
    tableLabelOverrides,
    draftCustomColumns,
    draftActivityTypes,
    pageOrientation,
    advancedConfig,
  ]);

  const applySnapshot = useCallback((snap) => {
    if (!snap) return;
    isRestoringRef.current = true;
    setTitleStyle(snap.titleStyle || {});
    setContentStyle(snap.contentStyle || {});
    setDisplayType(snap.displayType || "TABLE");
    setTextFormat(snap.textFormat || "INLINE");
    setListBullet(snap.listBullet || "bullet");
    setColumnWidthFormula(snap.columnWidthFormula || "");
    setCellAlignments(snap.cellAlignments || {});
    setColumnOverrides(snap.columnOverrides || {});
    setTableLabelOverrides(snap.tableLabelOverrides || {});
    setDraftCustomColumns(snap.draftCustomColumns || []);
    setDraftActivityTypes(snap.draftActivityTypes || []);
    setPageOrientation(snap.pageOrientation || "auto");
    setAdvancedConfig(snap.advancedConfig || {});
    setTimeout(() => {
      isRestoringRef.current = false;
    }, 50);
  }, []);

  const handleUndo = useCallback(() => {
    const current = getCurrentSnapshot();
    const prev = undo(current);
    if (!prev) return;
    applySnapshot(prev);
  }, [getCurrentSnapshot, undo, applySnapshot]);

  const handleRedo = useCallback(() => {
    const current = getCurrentSnapshot();
    const next = redo(current);
    if (!next) return;
    applySnapshot(next);
  }, [getCurrentSnapshot, redo, applySnapshot]);

  useEffect(() => {
    if (!isOpen) {
      isInitializedRef.current = false;
      initializedBlockKeyRef.current = null;
      return;
    }
    if (!block) return;
    const blockKey = `${block.id ?? block.code ?? ""}`;
    if (isInitializedRef.current && initializedBlockKeyRef.current === blockKey) return;
    initializedBlockKeyRef.current = blockKey;
    const rawCfg = block.style_config || {};
    const initTitle = rawCfg.title_style || {};
    const initContent = rawCfg.content_style || (rawCfg.title_style ? {} : rawCfg);
    setTitleStyle(initTitle);
    setContentStyle(initContent);
    const initDisplay = resolveNormalizedDisplayType(block);
    setDisplayType(initDisplay);
    const initTextFormat = (block.config || {}).text_format || "INLINE";
    setTextFormat(initTextFormat);
    const initListBullet = (block.config || {}).list_bullet || "bullet";
    setListBullet(initListBullet);
    const initAdvanced = extractAdvancedConfig(block.config || {});
    setAdvancedConfig(initAdvanced);
    const initColOverrides = (block.config || {}).column_overrides || {};
    setColumnOverrides(initColOverrides);
    const resolvedCode = (block.config || {}).table_code || (block.config || {}).code || block.code?.toLowerCase();
    const initActivities = resolveInitialActivities(block.config || {}, resolvedCode);
    setDraftActivityTypes(initActivities);
    const initOrientation = (block.config || {}).page_orientation || "auto";
    setPageOrientation(initOrientation);
    const savedFormula = (block.config || {}).column_widths_formula;
    const isSched = resolvedCode === TEACHING_SESSIONS_CODE;
    const defaultFormula = isSched
      ? buildScheduleDefaultWidthFormula(initActivities)
      : DEFAULT_COLUMN_WIDTH_FORMULAS[resolvedCode] || "";
    const initFormula = savedFormula || defaultFormula;
    setColumnWidthFormula(initFormula);
    const initAlignments = (block.config || {}).cell_alignments || {};
    setCellAlignments(initAlignments);
    let rawLabels = blockLayout?.label_overrides?.[resolvedCode] ||
                    blockLayout?.label_overrides?.[resolvedCode?.toUpperCase?.()] ||
                    blockLayout?.label_overrides?.[resolvedCode?.toLowerCase?.()] || {};
    while (rawLabels && typeof rawLabels === "object") {
      const nestedKey = Object.keys(rawLabels).find(
        (k) => typeof k === "string" && k.toLowerCase() === resolvedCode?.toLowerCase()
      );
      if (!nestedKey || typeof rawLabels[nestedKey] !== "object") break;
      rawLabels = rawLabels[nestedKey];
    }
    const existingLabels = rawLabels && typeof rawLabels === "object" ? rawLabels : {};
    setTableLabelOverrides({ ...existingLabels });

    const filtered = (customColumns || []).filter(
      (c) => Boolean(c.table_code && c.table_code === resolvedCode),
    );
    setDraftCustomColumns(filtered);

    reset({
      titleStyle: initTitle,
      contentStyle: initContent,
      displayType: initDisplay,
      textFormat: initTextFormat,
      listBullet: initListBullet,
      columnWidthFormula: initFormula,
      cellAlignments: initAlignments,
      columnOverrides: initColOverrides,
      tableLabelOverrides: { ...existingLabels },
      draftCustomColumns: [...filtered],
      draftActivityTypes: initActivities.map((a) => ({ ...a })),
      pageOrientation: initOrientation,
      advancedConfig: { ...initAdvanced },
    });
    isInitializedRef.current = true;
  }, [isOpen, block, blockLayout, customColumns, reset]);

  useEffect(() => {
    if (!isInitializedRef.current || isRestoringRef.current) return;
    const timer = setTimeout(() => {
      pushSnapshot(getCurrentSnapshot());
    }, 350);
    return () => clearTimeout(timer);
  }, [
    titleStyle,
    contentStyle,
    displayType,
    textFormat,
    listBullet,
    columnWidthFormula,
    cellAlignments,
    columnOverrides,
    tableLabelOverrides,
    draftCustomColumns,
    draftActivityTypes,
    pageOrientation,
    advancedConfig,
    getCurrentSnapshot,
    pushSnapshot,
  ]);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (!isOpen) return;
      const isCtrlOrCmd = e.ctrlKey || e.metaKey;
      if (!isCtrlOrCmd) return;
      if (e.key.toLowerCase() === "z" && !e.shiftKey) {
        e.preventDefault();
        handleUndo();
        return;
      }
      if ((e.key.toLowerCase() === "z" && e.shiftKey) || e.key.toLowerCase() === "y") {
        e.preventDefault();
        handleRedo();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, handleUndo, handleRedo]);

  const isDirty = useMemo(() => {
    if (!block) return false;
    const rawCfg = block.style_config || {};
    const initTitle = rawCfg.title_style || {};
    const initContent = rawCfg.content_style || (rawCfg.title_style ? {} : rawCfg);
    if (!areObjectsEqual(titleStyle, initTitle)) return true;
    if (!areObjectsEqual(contentStyle, initContent)) return true;

    const cfg = block.config || {};
    const initialDisplay = resolveNormalizedDisplayType(block);
    if (isDisplayTypeSupported && initialDisplay !== displayType) return true;
    if (isDisplayTypeSupported && tableCode === "credit" && (cfg.text_format || "INLINE") !== textFormat) return true;
    if ((isDisplayTypeSupported || tableCode === "learning_material") && (cfg.list_bullet || "bullet") !== listBullet) return true;
    if (!areObjectsEqual(advancedConfig, extractAdvancedConfig(cfg))) return true;
    const resolvedCode = cfg.table_code || cfg.code || block.code?.toLowerCase();
    const initialActs = resolveInitialActivities(cfg, resolvedCode);
    if (!areActivityListsEqual(draftActivityTypes, initialActs)) return true;
    if ((cfg.page_orientation || "auto") !== pageOrientation) return true;

    const savedFormula = (cfg.column_widths_formula || "").trim();
    const isSched = resolvedCode === TEACHING_SESSIONS_CODE;
    const defaultFormula = (
      isSched
        ? buildScheduleDefaultWidthFormula(initialActs)
        : DEFAULT_COLUMN_WIDTH_FORMULAS[resolvedCode] || ""
    ).trim();
    const effectiveInitialFormula = savedFormula || defaultFormula;
    if ((columnWidthFormula || "").trim() !== effectiveInitialFormula) return true;
    if (!areObjectsEqual(cellAlignments, cfg.cell_alignments || {})) return true;
    if (!areObjectsEqual(columnOverrides, cfg.column_overrides || {})) return true;

    const initLabels = blockLayout?.label_overrides?.[resolvedCode] || {};
    if (!areObjectsEqual(tableLabelOverrides, initLabels)) return true;

    if (draftCustomColumns.some((c) => c.is_draft || c.is_dirty)) return true;
    const initialCustomCount = (customColumns || []).filter(
      (c) => Boolean(c.table_code && c.table_code === resolvedCode)
    ).length;
    if (draftCustomColumns.length !== initialCustomCount) return true;

    return false;
  }, [
    block,
    blockLayout,
    titleStyle,
    contentStyle,
    displayType,
    textFormat,
    listBullet,
    columnWidthFormula,
    cellAlignments,
    columnOverrides,
    tableLabelOverrides,
    draftCustomColumns,
    draftActivityTypes,
    pageOrientation,
    advancedConfig,
    customColumns,
    isDisplayTypeSupported,
    tableCode,
  ]);

  return {
    titleStyle,
    setTitleStyle,
    contentStyle,
    setContentStyle,
    displayType,
    setDisplayType,
    textFormat,
    setTextFormat,
    listBullet,
    setListBullet,
    columnOverrides,
    setColumnOverrides,
    columnWidthFormula,
    setColumnWidthFormula,
    cellAlignments,
    setCellAlignments,
    tableLabelOverrides,
    setTableLabelOverrides,
    draftCustomColumns,
    setDraftCustomColumns,
    draftActivityTypes,
    setDraftActivityTypes,
    pageOrientation,
    setPageOrientation,
    advancedConfig,
    setAdvancedConfig,
    handleUndo,
    handleRedo,
    canUndo,
    canRedo,
    isDirty,
  };
};

export default useBlockDrawerHistory;
