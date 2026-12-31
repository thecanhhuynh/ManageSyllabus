const OBJECTIVE_OUTCOMES_COLUMNS = [
  { key: "col_objective", defaultLabel: "Mục tiêu/Objective" },
  { key: "col_content", defaultLabel: "Mô tả/Content" },
  { key: "col_plo", defaultLabel: "CĐR CTĐT (PLO)" },
];

const ASSESSMENT_METHOD_COLUMNS = [
  { key: "col_type", defaultLabel: "Thành phần đánh giá/Type of assessment" },
  { key: "col_method", defaultLabel: "Bài đánh giá/Assessment methods" },
  { key: "col_time", defaultLabel: "Thời điểm/Assessment time" },
  { key: "col_clo", defaultLabel: "CĐR môn học/CLOs" },
  { key: "col_weight", defaultLabel: "Tỷ lệ %/Weight %" },
];

export const DEFAULT_SCHEDULE_ACTIVITIES = [
  { id: 3, name: "Tự học (Self-study)" },
  { id: 1, name: "Hoạt động trên lớp (Offline)" },
  { id: 2, name: "Hoạt động trực tuyến (Online)" },
];

const NUMERIC_CUSTOM_COLUMN_TYPES = new Set(["int", "decimal", "float", "number"]);

export const splitCreditCustomColumns = (customCols = []) => {
  if (!Array.isArray(customCols) || customCols.length < 2) {
    return { gridCols: Array.isArray(customCols) ? customCols : [], hybridCols: [] };
  }
  const gridCols = [];
  const hybridCols = [];
  customCols.forEach((col) => {
    const colType = String(col?.column_type || "text").trim().toLowerCase();
    if (NUMERIC_CUSTOM_COLUMN_TYPES.has(colType)) {
      gridCols.push(col);
      return;
    }
    hybridCols.push(col);
  });
  return { gridCols, hybridCols };
};

export const classifyScheduleActivity = (name = "") => {
  const norm = String(name || "").trim().toLowerCase();
  if (norm.includes("tự học") || norm.includes("self")) return "self_study";
  if (norm.includes("trực tuyến") || norm.includes("online")) return "online";
  if (
    norm.includes("trực tiếp") ||
    norm.includes("trên lớp") ||
    norm.includes("offline") ||
    norm.includes("ftf")
  ) {
    return "offline";
  }
  return "";
};

const ACTIVITY_STANDARD_KEYS = {
  self_study: ["col_self_act", "col_self_hrs"],
  offline: ["col_ftf_act", "col_ftf_hrs"],
  online: ["col_online_act", "col_online_hrs"],
};

export const buildScheduleDefaultColumns = (activityTypes) => {
  const items =
    Array.isArray(activityTypes) && activityTypes.length > 0
      ? activityTypes
      : DEFAULT_SCHEDULE_ACTIVITIES;
  const usedCats = new Set();
  const cols = [
    { key: "col_session", defaultLabel: "Tuần/buổi học/Week Section" },
    { key: "col_content", defaultLabel: "Nội dung/Content" },
    { key: "col_clo", defaultLabel: "CĐR môn học/CLOs" },
  ];

  items.forEach((act, idx) => {
    const cat = classifyScheduleActivity(act?.name);
    const useStd = Boolean(ACTIVITY_STANDARD_KEYS[cat] && !usedCats.has(cat));
    if (useStd) usedCats.add(cat);
    const suffix = act?.id ?? idx;
    const [actKey, hrsKey] = useStd
      ? ACTIVITY_STANDARD_KEYS[cat]
      : [`col_act_${suffix}`, `col_hrs_${suffix}`];
    const shortLabel = act?.name || `HĐ ${idx + 1}`;
    cols.push({ key: actKey, defaultLabel: `Hoạt động (${shortLabel})` });
    cols.push({ key: hrsKey, defaultLabel: `Số giờ (${shortLabel})` });
  });

  cols.push({ key: "col_assessment", defaultLabel: "Bài đánh giá/Student assessment" });
  cols.push({
    key: "col_material",
    defaultLabel: "Tài liệu chính và tài liệu tham khảo/Textbooks and materials",
  });
  return cols;
};

export const buildScheduleDefaultWidthFormula = (activityTypes) => {
  const items =
    Array.isArray(activityTypes) && activityTypes.length > 0
      ? activityTypes
      : DEFAULT_SCHEDULE_ACTIVITIES;
  const parts = ["0.85", "2.6", "0.9"];
  items.forEach((act) => {
    const isOffline = classifyScheduleActivity(act?.name) === "offline";
    parts.push(isOffline ? "2" : "1.8", "0.65");
  });
  parts.push("1.3", "1.3");
  return parts.join(" ");
};

export const TEACHING_SESSIONS_CODE = "teaching_sessions";

const TEACHING_SCHEDULE_COLUMNS = buildScheduleDefaultColumns(DEFAULT_SCHEDULE_ACTIVITIES);
const TEACHING_SCHEDULE_DEFAULT_LABELS = TEACHING_SCHEDULE_COLUMNS.map((c) => c.defaultLabel);
const OBJECTIVE_OUTCOMES_DEFAULT_LABELS = OBJECTIVE_OUTCOMES_COLUMNS.map((c) => c.defaultLabel);
const ASSESSMENT_METHOD_DEFAULT_LABELS = ASSESSMENT_METHOD_COLUMNS.map((c) => c.defaultLabel);
const DEFAULT_SCHEDULE_WIDTH_FORMULA = buildScheduleDefaultWidthFormula(
  DEFAULT_SCHEDULE_ACTIVITIES,
);

export const TABLE_DEFAULT_COLUMNS = {
  lecturer_info: ["Khoa/Bộ môn", "Giảng viên", "Email", "Phòng làm việc"],
  credit: ["Tổng số/Total", "Lý thuyết/Theory", "Thực hành/Practice", "Số giờ tự học/Self-study"],
  requirement_subject: ["STT/No.", "Môn học điều kiện/Requirements", "Mã môn học/Code"],
  objective_outcomes: OBJECTIVE_OUTCOMES_DEFAULT_LABELS,
  course_learning_outcomes: ["Mục tiêu (CO)", "CĐR môn học (CLO)", "Nội dung/Content"],
  assessment_method: ASSESSMENT_METHOD_DEFAULT_LABELS,
  assessment_methods: ASSESSMENT_METHOD_DEFAULT_LABELS,
  [TEACHING_SESSIONS_CODE]: TEACHING_SCHEDULE_DEFAULT_LABELS,
};

export const DEFAULT_COLUMN_LABELS = {
  lecturer_info: [
    { key: "faculty", defaultLabel: "Khoa/Bộ môn/Faculty/Division" },
    { key: "lecturer", defaultLabel: "Giảng viên/Academics" },
    { key: "email", defaultLabel: "Địa chỉ email liên hệ/Email" },
    { key: "room", defaultLabel: "Phòng làm việc/Room" },
  ],
  credit: [
    { key: "credit_total", defaultLabel: "Tổng số/Total" },
    { key: "number_theory", defaultLabel: "Lý thuyết/Theory" },
    { key: "number_practice", defaultLabel: "Thực hành/Practice" },
    { key: "hour_self_study", defaultLabel: "Số giờ tự học/Self-study" },
  ],
  requirement_subject: [
    { key: "col_index", defaultLabel: "STT/No." },
    { key: "col_name", defaultLabel: "Môn học điều kiện/Requirements" },
    { key: "col_code", defaultLabel: "Mã môn học/Code" },
  ],
  objective_outcomes: OBJECTIVE_OUTCOMES_COLUMNS,
  course_learning_outcomes: [
    { key: "col_co", defaultLabel: "Mục tiêu (CO)" },
    { key: "col_clo", defaultLabel: "CĐR môn học (CLO)" },
    { key: "col_content", defaultLabel: "Nội dung/Content" },
  ],
  learning_material: [
    { key: "col_index", defaultLabel: "STT/No." },
    { key: "col_name", defaultLabel: "Tên tài liệu/Title" },
    { key: "col_author", defaultLabel: "Tác giả/Author" },
    { key: "col_type", defaultLabel: "Loại/Type" },
  ],
  assessment_method: ASSESSMENT_METHOD_COLUMNS,
  assessment_methods: ASSESSMENT_METHOD_COLUMNS,
  [TEACHING_SESSIONS_CODE]: TEACHING_SCHEDULE_COLUMNS,
};

export const FONT_OPTIONS = [
  { label: "Times New Roman (Chuẩn)", value: "Times New Roman" },
  { label: "Arial", value: "Arial" },
  { label: "Calibri", value: "Calibri" },
  { label: "Roboto", value: "Roboto" },
];

export const ALIGN_OPTIONS = [
  { label: "Căn trái", value: "LEFT" },
  { label: "Căn giữa", value: "CENTER" },
  { label: "Căn phải", value: "RIGHT" },
  { label: "Căn đều 2 bên", value: "JUSTIFY" },
];

export const NESTED_TABLE_LEVELS = {
  course_learning_outcomes: [
    { value: "root", label: "Cấp CO (gộp ô)" },
    { value: "clos", label: "Cấp CLO (từng dòng)" },
  ],
  assessment_method: [
    { value: "root", label: "Cấp Loại (gộp ô)" },
    { value: "methods", label: "Cấp Bài (từng dòng)" },
  ],
};

export const UNSUPPORTED_CUSTOM_COLUMN = new Set(["learning_material"]);

export const SCHEDULE_PRESETS = [
  { label: "Ghi chú GV", column_type: "text", default_value: "-" },
  { label: "Phòng / Teams", column_type: "text", default_value: "Trực tiếp" },
  { label: "Trợ giảng", column_type: "text", default_value: "Không có" },
  { label: "Hạn nộp bài", column_type: "date", default_value: "" },
];

export const COLUMN_TYPE_META = {
  text: { value: "text", label: "Văn bản", isNumeric: false },
  int: { value: "int", label: "Số nguyên", isNumeric: true },
  float: { value: "float", label: "Số thập phân", isNumeric: true },
  decimal: { value: "decimal", label: "Số thập phân", isNumeric: true },
  boolean: { value: "boolean", label: "Có / Không", isNumeric: false },
  date: { value: "date", label: "Ngày tháng", isNumeric: false },
};

export const COLUMN_TYPE_LABELS = {
  text: COLUMN_TYPE_META.text.label,
  int: COLUMN_TYPE_META.int.label,
  float: COLUMN_TYPE_META.float.label,
  decimal: COLUMN_TYPE_META.decimal.label,
  boolean: COLUMN_TYPE_META.boolean.label,
  date: COLUMN_TYPE_META.date.label,
};

export const COLUMN_TYPE_OPTIONS = [
  { label: COLUMN_TYPE_META.text.label, value: "text" },
  { label: COLUMN_TYPE_META.int.label, value: "int" },
  { label: COLUMN_TYPE_META.float.label, value: "float" },
  { label: COLUMN_TYPE_META.boolean.label, value: "boolean" },
  { label: COLUMN_TYPE_META.date.label, value: "date" },
];

export const getColumnTypeLabel = (columnType) =>
  COLUMN_TYPE_LABELS[String(columnType || "text").toLowerCase()] || COLUMN_TYPE_META.text.label;

export const ADMINISTRATIVE_COLORS = [
  { label: "Đen (mặc định)", colors: ["#000000"] },
  { label: "Đỏ (nhấn mạnh)", colors: ["#C00000", "#FF0000"] },
  { label: "Xanh navy (tiêu đề)", colors: ["#1F4E79", "#0070C0"] },
  { label: "Xanh lá", colors: ["#375623"] },
  { label: "Xám", colors: ["#595959", "#808080"] },
  { label: "Cam", colors: ["#ED7D31"] },
  { label: "Tím", colors: ["#7030A0"] },
];

export const DEFAULT_COLUMN_WIDTH_FORMULAS = {
  lecturer_info: "4 8",
  credit: "3 3 3 3",
  requirement_subject: "1.5 7.5 3",
  objective_outcomes: "2 7.5 2.5",
  course_learning_outcomes: "2 2.5 7.5",
  assessment_method: "2.9 3 2.6 2.3 1.2",
  assessment_methods: "2.9 3 2.6 2.3 1.2",
  [TEACHING_SESSIONS_CODE]: DEFAULT_SCHEDULE_WIDTH_FORMULA,
  learning_material: "1 6 3 2",
};

export const getDefaultWidthFormula = (tableCode, colCount) => {
  if (!colCount || colCount <= 0) return "";
  const baseFormula = tableCode ? DEFAULT_COLUMN_WIDTH_FORMULAS[tableCode] : null;
  if (!baseFormula) {
    return Array(colCount).fill(Number((12 / colCount).toFixed(1))).join(" ");
  }
  const baseTokens = baseFormula
    .trim()
    .split(/\s+/)
    .map((n) => parseFloat(n))
    .filter((n) => n > 0);
  if (baseTokens.length === colCount) {
    return baseFormula;
  }
  if (colCount > baseTokens.length) {
    const isSchedule =
      tableCode.includes("schedule") ||
      tableCode.includes("session") ||
      colCount >= 11;
    const extra = isSchedule ? 1.2 : 1.0;
    const extras = Array(colCount - baseTokens.length).fill(extra);
    return [...baseTokens, ...extras].join(" ");
  }
  return baseTokens.slice(0, colCount).join(" ");
};
