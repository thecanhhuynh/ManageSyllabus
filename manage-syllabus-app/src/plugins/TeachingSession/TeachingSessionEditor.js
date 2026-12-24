import React, {useEffect, useMemo, useState, useRef, memo} from "react";
import {
  Input,
  InputNumber,
  Select,
  Button,
  Row,
  Col,
  Collapse,
  Modal,
  Tooltip,
  message,
} from "antd";
import {PlusOutlined, DeleteOutlined, SearchOutlined} from "@ant-design/icons";
import TeachingActivityService from "../../services/teachingActivityService";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import {WarningAlert, CloTagSelector} from "../../components/common";
import {DEFAULT_SCHEDULE_ACTIVITIES} from "../../components/block_styler";

const {TextArea} = Input;
const {Panel} = Collapse;
const EMPTY_ARRAY = [];
const EMPTY_OBJECT = {};

/**
 * Tạo nhãn rút gọn thống nhất cho loại hoạt động:
 * ưu tiên phần trong ngoặc đơn; nếu không có thì ghép chữ cái đầu viết hoa của từng từ.
 */
const buildActivityShortLabel = (typeName) => {
  const raw = String(typeName || "").trim();
  if (!raw) return "HĐ";

  const parenMatch = raw.match(/\(([^)]+)\)/);
  if (parenMatch && parenMatch[1].trim()) {
    return parenMatch[1].trim();
  }

  const words = raw.split(/\s+/).filter(Boolean);
  if (words.length === 1) return words[0];
  return words.map((word) => word[0].toLocaleUpperCase("vi-VN")).join("");
};

/**
 * Xác định khóa nhãn tùy biến, nhãn rút gọn và cờ tự học
 * dựa trên tên loại hoạt động giảng dạy.
 */
const resolveActivityMeta = (typeName) => {
  const normalized = (typeName || "").trim().toLowerCase();
  const shortLabel = buildActivityShortLabel(typeName);
  if (normalized.includes("tự học") || normalized.includes("self")) {
    return {
      labelKey: "col_self_act",
      shortLabel,
      isSelfStudy: true,
    };
  }
  if (normalized.includes("trực tuyến") || normalized.includes("online")) {
    return {
      labelKey: "col_online_act",
      shortLabel,
      isSelfStudy: false,
    };
  }
  if (
    normalized.includes("trực tiếp") ||
    normalized.includes("trên lớp") ||
    normalized.includes("offline") ||
    normalized.includes("ftf")
  ) {
    return {
      labelKey: "col_ftf_act",
      shortLabel,
      isSelfStudy: false,
    };
  }
  return {
    labelKey: null,
    shortLabel,
    isSelfStudy: false,
  };
};

const normalizeName = (val) => String(val || "").trim().toLowerCase();

const getActivityName = (act) =>
  String(act?.name || act?.activity_type?.name || "").trim();

const findActivityRecord = (activities, targetName) => {
  if (!Array.isArray(activities)) return null;
  const targetNorm = normalizeName(targetName);
  return (
    activities.find((act) => normalizeName(getActivityName(act)) === targetNorm) ||
    null
  );
};

/**
 * Cập nhật trường nội dung hoặc số giờ của hoạt động theo tên,
 * hoặc thêm mới bản ghi nếu hoạt động chưa tồn tại trong buổi học.
 */
const upsertActivityList = (activities, activityName, field, val) => {
  const currentActs = Array.isArray(activities) ? [...activities] : [];
  const targetNorm = normalizeName(activityName);
  const existingIdx = currentActs.findIndex(
    (act) => normalizeName(getActivityName(act)) === targetNorm,
  );

  if (existingIdx < 0) {
    return [
      ...currentActs,
      {
        name: activityName,
        content: field === "content" ? val : "",
        hours: field === "hours" ? val : 0,
        position: currentActs.length,
      },
    ];
  }

  return currentActs.map((act, idx) =>
    idx === existingIdx
      ? {...act, name: activityName, [field]: val}
      : act,
  );
};

/**
 * Hợp nhất danh sách cột hoạt động từ cấu hình mẫu và dữ liệu buổi học hiện tại,
 * loại bỏ trùng lặp theo tên đã chuẩn hóa.
 */
const mergeSessionActivityColumns = (templateActivities, sessionActivities) => {
  const merged = [];
  const seen = new Set();
  (templateActivities || []).forEach((t) => {
    const name = String(t?.name || "").trim();
    const norm = normalizeName(name);
    if (!norm || seen.has(norm)) return;
    seen.add(norm);
    merged.push({name});
  });
  (sessionActivities || []).forEach((act) => {
    const name = getActivityName(act);
    const norm = normalizeName(name);
    if (!norm || seen.has(norm)) return;
    seen.add(norm);
    merged.push({name});
  });
  return merged;
};

/**
 * Suy ra khóa nhóm lịch trình (morning, evening hoặc practice) từ tên nhóm.
 */
const resolveScheduleGroupKey = (groupName = "") => {
  const norm = String(groupName || "").trim().toLowerCase();
  if (norm.includes("thực hành") || norm.includes("practice")) return "practice";
  if (norm.includes("chiều") || norm.includes("tối") || norm.includes("evening")) {
    return "evening";
  }
  return "morning";
};

/**
 * Tính tổng số giờ theo từng loại hoạt động và tổng giờ giảng dạy
 * (loại trừ hoạt động tự học) trên toàn bộ lịch trình.
 */
const computeScheduleHours = (referenceData) => {
  const hoursMap = {};
  let teachingHours = 0;

  (referenceData || []).forEach((group) => {
    (group?.teaching_sessions || []).forEach((session) => {
      if (!Array.isArray(session?.session_activities)) return;
      session.session_activities.forEach((act) => {
        const actName = getActivityName(act);
        const key = normalizeName(actName);
        if (!key) return;
        const hours = Number(act?.hours || 0);
        hoursMap[key] = (hoursMap[key] || 0) + hours;
        if (!resolveActivityMeta(actName).isSelfStudy) {
          teachingHours += hours;
        }
      });
    });
  });

  return {hoursByName: hoursMap, totalTeachingHours: teachingHours};
};

/**
 * Hiển thị hàng ô nhập mô tả và số giờ cho từng loại hoạt động của một buổi học.
 */
const ActivityInputsRow = ({
  session,
  activityTypes,
  scheduleLabels,
  readOnly,
  onActivityChange,
}) => {
  const columns = mergeSessionActivityColumns(
    activityTypes,
    session.session_activities,
  );
  const colSpan = Math.max(8, Math.floor(24 / Math.max(1, columns.length)));

  return (
    <Row gutter={[16, 16]} className="mt-4">
      {columns.map((item, idx) => {
        const meta = resolveActivityMeta(item.name);
        const found = findActivityRecord(session.session_activities, item.name);
        const currentContent = found?.content ?? "";
        const currentHours = Number(found?.hours ?? 0);
        const customTitle =
          (meta.labelKey && scheduleLabels[meta.labelKey]) || item.name;

        return (
          <Col span={colSpan} key={`${item.name}_${idx}`}>
            <div className="bg-white border border-gray-200 p-3 rounded-lg shadow-sm">
              <div className="text-[10px] font-bold uppercase tracking-wider mb-2 text-gray-600">
                {customTitle}
              </div>
              <TextArea
                autoSize={{minRows: 2, maxRows: 4}}
                placeholder="Mô tả hoạt động..."
                className="rounded-md text-sm mb-3"
                value={currentContent}
                disabled={readOnly}
                onChange={(e) =>
                  onActivityChange(item.name, "content", e.target.value)
                }
              />
              <div className="flex items-center gap-2">
                <span className="text-[10px] font-bold text-gray-500 uppercase whitespace-nowrap">
                  Số giờ:
                </span>
                <InputNumber
                  min={0}
                  step={0.5}
                  className="w-full rounded-md"
                  placeholder="0"
                  value={currentHours}
                  disabled={readOnly}
                  onChange={(val) =>
                    onActivityChange(item.name, "hours", Number(val || 0))
                  }
                />
              </div>
            </div>
          </Col>
        );
      })}
    </Row>
  );
};

/**
 * Biểu mẫu chỉnh sửa chi tiết một buổi học gồm số buổi, nội dung,
 * các hoạt động, liên kết CLO/đánh giá/tài liệu và cột tùy biến.
 */
const SessionContent = ({
  session,
  groupKey = "morning",
  cloOptions,
  assessmentOptions,
  materialOptions,
  activityTypes = DEFAULT_SCHEDULE_ACTIVITIES,
  readOnly = false,
  onChange,
}) => {
  const labelOverrides =
    useSyllabusStore((state) => state.labelOverrides) || EMPTY_OBJECT;
  const scheduleLabels =
    labelOverrides.teaching_sessions || labelOverrides.teaching_schedule || EMPTY_OBJECT;
  const customColumns =
    useSyllabusStore((state) => state.customColumns) || EMPTY_ARRAY;
  const customValues =
    useSyllabusStore((state) => state.customValues) || EMPTY_OBJECT;
  const updateCustomValue = useSyllabusStore(
    (state) => state.updateCustomValue,
  );

  const scheduleCustomCols = customColumns.filter(
    (c) =>
      (c.table_code === "teaching_sessions" || c.table_code === "teaching_schedule") &&
      c.is_active !== false,
  );
  const effectiveActivityTypes =
    activityTypes.length > 0 ? activityTypes : DEFAULT_SCHEDULE_ACTIVITIES;

  const handleActivityChange = (activityName, field, val) => {
    const nextActs = upsertActivityList(
      session.session_activities,
      activityName,
      field,
      val,
    );
    onChange({...session, session_activities: nextActs});
  };

  const handleFieldChange = (field, val) => {
    onChange({...session, [field]: val});
  };

  const handleRelationChange = (field, selectedIds) => {
    onChange({
      ...session,
      [field]: (selectedIds || []).map((id) => ({id})),
    });
  };

  const selectedCloIds = useMemo(
    () =>
      (session.course_learning_outcomes || []).map((v) =>
        typeof v === "object" ? v.id : v,
      ),
    [session.course_learning_outcomes],
  );
  const selectedAssessmentIds = useMemo(
    () =>
      (session.assessments || []).map((v) =>
        typeof v === "object" ? v.id : v,
      ),
    [session.assessments],
  );
  const selectedMaterialIds = useMemo(
    () =>
      (session.learning_materials || []).map((v) =>
        typeof v === "object" ? v.id : v,
      ),
    [session.learning_materials],
  );

  return (
    <>
      <Row gutter={16}>
        <Col span={24}>
          <div className="text-[11px] font-bold text-gray-500 uppercase tracking-wider mb-1">
            {scheduleLabels.col_content || "Nội dung giảng dạy"}
          </div>
          <TextArea
            autoSize={{minRows: 3, maxRows: 15}}
            placeholder="Nhập nội dung bài giảng..."
            className="rounded-md text-sm"
            value={session.content ?? ""}
            disabled={readOnly}
            onChange={(e) => handleFieldChange("content", e.target.value)}
          />
        </Col>
      </Row>

      <ActivityInputsRow
        session={session}
        activityTypes={effectiveActivityTypes}
        scheduleLabels={scheduleLabels}
        readOnly={readOnly}
        onActivityChange={handleActivityChange}
      />

      <div className="border-t border-gray-100 mt-[16px] pt-4">
        <Row gutter={16}>
          <Col span={8}>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
              {scheduleLabels.col_clo || "Đáp ứng CLOs"}
            </div>
            <CloTagSelector
              selectedIds={selectedCloIds}
              options={cloOptions}
              disabled={readOnly}
              placeholder="+ CLO"
              onChange={(ids) =>
                handleRelationChange("course_learning_outcomes", ids)
              }
            />
          </Col>
          <Col span={8}>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
              {scheduleLabels.col_assessment || "Đánh giá (Assessments)"}
            </div>
            <Select
              mode="multiple"
              allowClear
              options={assessmentOptions}
              placeholder="Chọn phương pháp..."
              className="w-full rounded-md"
              value={selectedAssessmentIds}
              disabled={readOnly}
              onChange={(ids) => handleRelationChange("assessments", ids)}
            />
          </Col>
          <Col span={8}>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
              {scheduleLabels.col_material || "Tài liệu học tập"}
            </div>
            <Select
              mode="multiple"
              allowClear
              options={materialOptions}
              placeholder="Chọn tài liệu..."
              className="w-full rounded-md"
              value={selectedMaterialIds}
              disabled={readOnly}
              onChange={(ids) =>
                handleRelationChange("learning_materials", ids)
              }
            />
          </Col>
        </Row>
      </div>

      {scheduleCustomCols.length > 0 && (
        <div className="border-t border-gray-100 mt-4 pt-3">
          <Row gutter={16}>
            {scheduleCustomCols.map((col) => {
              const sessionKey = session.session_no || session.id || 0;
              const scopedKey = `${col.id}_${groupKey}_${sessionKey}`;
              const legacyKey = `${col.id}_${sessionKey}`;
              const val =
                customValues[scopedKey] ??
                customValues[legacyKey] ??
                customValues[col.id] ??
                col.default_value ??
                "";
              return (
                <Col
                  span={Math.max(
                    6,
                    Math.floor(24 / scheduleCustomCols.length),
                  )}
                  key={col.id || col.column_key}
                >
                  <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
                    {col.column_label}
                  </div>
                  <Input
                    placeholder={`Nhập ${col.column_label}...`}
                    className="w-full rounded-md text-sm font-normal text-gray-700"
                    value={val}
                    disabled={readOnly}
                    onChange={(e) => updateCustomValue(scopedKey, e.target.value)}
                  />
                </Col>
              );
            })}
          </Row>
        </div>
      )}
    </>
  );
};

const computeSessionTotalHours = (session) =>
  (session?.session_activities || []).reduce(
    (sum, act) => sum + (Number(act?.hours) || 0),
    0,
  );

const summarizeGroupActivityHours = (sessions, activityTypes) => {
  const effectiveTypes =
    activityTypes.length > 0 ? activityTypes : DEFAULT_SCHEDULE_ACTIVITIES;
  return effectiveTypes.map((act) => {
    const meta = resolveActivityMeta(act.name);
    const total = (sessions || []).reduce((sum, s) => {
      const rec = findActivityRecord(s?.session_activities, act.name);
      return sum + (Number(rec?.hours) || 0);
    }, 0);
    return {name: meta.shortLabel, fullName: act.name, total};
  });
};

/**
 * Thẻ hiển thị một nhóm lịch trình giảng dạy cùng thanh KPI giờ, tìm kiếm nhanh
 * và danh sách buổi học dạng Accordion thu gọn chống phình.
 */
const ScheduleGroupCard = ({
  group,
  groupIdx,
  allGroups,
  activeGroupIdx,
  onSelectGroup,
  onOpenAddGroupModal,
  cloOptions,
  assessmentOptions,
  materialOptions,
  activityTypes,
  readOnly = false,
  onAddSession,
  onUpdateSession,
  onRemoveSession,
}) => {
  const [searchQuery, setSearchQuery] = useState("");
  const groupName =
    group?.schedule_group?.name || `Nhóm lịch trình ${groupIdx + 1}`;
  const groupKey = resolveScheduleGroupKey(groupName);
  const sessions = group?.teaching_sessions || EMPTY_ARRAY;

  const activitySummary = useMemo(
    () => summarizeGroupActivityHours(sessions, activityTypes),
    [sessions, activityTypes],
  );

  const visibleEntries = useMemo(() => {
    const kw = searchQuery.trim().toLowerCase();
    return sessions
      .map((session, originalIdx) => ({session, originalIdx}))
      .filter(({session, originalIdx}) => {
        if (!kw) return true;
        const noStr = String(session.session_no ?? originalIdx + 1);
        const contentStr = String(session.content || "").toLowerCase();
        return noStr.includes(kw) || contentStr.includes(kw);
      });
  }, [sessions, searchQuery]);

  return (
    <div className="w-full flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {(allGroups || []).map((g, idx) => {
            const name = g?.schedule_group?.name || `Nhóm ${idx + 1}`;
            const count = (g?.teaching_sessions || []).length;
            const isActive = idx === activeGroupIdx;
            return (
              <button
                key={g?.schedule_group?.id || `tab_${idx}`}
                type="button"
                onClick={() => onSelectGroup(idx)}
                className={`px-3.5 py-1.5 rounded-[8px] text-[13px] cursor-pointer transition-colors ${
                  isActive
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                {name} ({count})
              </button>
            );
          })}
          {!readOnly && (
            <button
              type="button"
              onClick={onOpenAddGroupModal}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-[8px] text-[13px] font-medium border border-dashed border-[#93c5fd] bg-[#f8fbff] text-[#1890ff] hover:bg-[#eff6ff] hover:border-[#1890ff] cursor-pointer transition-colors"
            >
              <PlusOutlined className="text-[11px]" />
              <span>Thêm lớp học</span>
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[12px] font-medium px-2.5 py-1 rounded-[6px] bg-slate-100 text-[#374151]">
            Tổng: {sessions.length} buổi
          </span>
          {activitySummary.map((item) => (
            <Tooltip key={item.fullName || item.name} title={item.fullName}>
              <span className="text-[12px] font-medium px-2.5 py-1 rounded-[6px] bg-slate-100 text-[#374151]">
                {item.name}: {item.total}h
              </span>
            </Tooltip>
          ))}
          {sessions.length > 0 && (
            <Input
              size="small"
              allowClear
              prefix={<SearchOutlined className="text-[#9ca3af]" />}
              placeholder="Tìm theo tuần / nội dung..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-[210px] h-8 rounded-[8px] text-[13px]"
            />
          )}
          {!readOnly && (
            <Button
              type="primary"
              size="small"
              onClick={onAddSession}
              icon={<PlusOutlined />}
              className="h-8 px-3.5 rounded-[8px] font-medium"
            >
              Thêm buổi học
            </Button>
          )}
        </div>
      </div>

      <div className="w-full">
        {visibleEntries.length === 0 ? (
          <div className="bg-white border border-[#e2e8f0] rounded-[10px] py-10 text-center text-[13px] text-[#9ca3af]">
            {sessions.length === 0
              ? `Chưa có buổi học nào trong "${groupName}". Nhấn "+ Thêm buổi học" để bắt đầu.`
              : "Không tìm thấy buổi học phù hợp với từ khóa tìm kiếm."}
          </div>
        ) : (
          <Collapse className="ms-teaching-collapse w-full bg-transparent border-none">
            {visibleEntries.map(({session, originalIdx: sIdx}) => {
              const sessionNo = sIdx + 1;
              const panelKey = session.id
                ? String(session.id)
                : `${groupIdx}_${sIdx}`;
              const cloCount = (session.course_learning_outcomes || []).length;
              const totalHrs = computeSessionTotalHours(session);
              const previewText = (session.content || "").trim();

              return (
                <Panel
                  header={
                    <div className="flex flex-wrap items-center justify-between gap-2 pr-2">
                      <div className="flex items-center gap-2.5 min-w-0 flex-1">
                        <span className="font-bold text-[#1890ff] shrink-0">
                          Buổi {sessionNo}
                        </span>
                        {previewText ? (
                          <span className="text-[13px] font-medium text-[#1f2937] truncate max-w-[520px]">
                            {previewText}
                          </span>
                        ) : (
                          <span className="text-[12px] text-amber-600 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded font-normal italic">
                            Chưa nhập nội dung
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {cloCount > 0 && (
                          <span className="text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-[#eff6ff] text-[#1890ff]">
                            {cloCount} CLO
                          </span>
                        )}
                        {totalHrs > 0 && (
                          <span className="text-[12px] font-medium px-2.5 py-0.5 rounded-[6px] bg-slate-100 text-[#4b5563]">
                            {totalHrs} giờ
                          </span>
                        )}
                      </div>
                    </div>
                  }
                  key={panelKey}
                  extra={
                    !readOnly ? (
                      <Button
                        type="text"
                        size="small"
                        danger
                        icon={<DeleteOutlined />}
                        className="hover:bg-red-50 font-medium"
                        onClick={(e) => {
                          e.stopPropagation();
                          onRemoveSession(sIdx);
                        }}
                      >
                        Xóa
                      </Button>
                    ) : null
                  }
                  className="mb-2.5 bg-white border border-[#e2e8f0] rounded-[10px] overflow-hidden"
                >
                  <SessionContent
                    session={session}
                    groupKey={groupKey}
                    cloOptions={cloOptions}
                    assessmentOptions={assessmentOptions}
                    materialOptions={materialOptions}
                    activityTypes={activityTypes}
                    readOnly={readOnly}
                    onChange={(updated) => onUpdateSession(sIdx, updated)}
                  />
                </Panel>
              );
            })}
          </Collapse>
        )}
      </div>
    </div>
  );
};

const getNextSessionNoInGroup = (groupSessions) => {
  let maxNo = 0;
  (groupSessions || []).forEach((s) => {
    const no = Number(s?.session_no || 0);
    if (no > maxNo) maxNo = no;
  });
  return maxNo + 1;
};

/**
 * Trình chỉnh sửa lịch trình giảng dạy theo nhóm, đồng bộ cấu trúc nhóm lịch trình
 * và cảnh báo độ lệch tổng giờ giảng dạy so với định mức tín chỉ (BR-05).
 */
const TeachingSessionEditor = ({item, readOnly = false}) => {
  const [scheduleGroupOptions, setScheduleGroupOptions] = useState([]);
  const hasInitializedRef = useRef(false);

  const storeActivityTypes = useSyllabusStore(
    (state) => state.teachingActivityTypes,
  );
  const activityTypes = useMemo(
    () =>
      Array.isArray(storeActivityTypes) && storeActivityTypes.length > 0
        ? storeActivityTypes
        : DEFAULT_SCHEDULE_ACTIVITIES,
    [storeActivityTypes],
  );

  const referenceData = useSyllabusStore(
    (state) =>
      state.localBlocks[item.code]?.data?.reference_data || EMPTY_ARRAY,
  );
  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);

  const rawCloData = useSyllabusStore((state) => {
    const target = Object.values(state.localBlocks).find(
      (b) => b.data?.code === "course_learning_outcomes",
    );
    return target?.data?.reference_data || EMPTY_ARRAY;
  });

  const rawAssessmentData = useSyllabusStore((state) => {
    const target = Object.values(state.localBlocks).find(
      (b) => b.data?.code === "assessment_method",
    );
    return target?.data?.reference_data || EMPTY_ARRAY;
  });

  const rawMaterialData = useSyllabusStore((state) => {
    const target = Object.values(state.localBlocks).find(
      (b) => b.data?.code === "learning_material",
    );
    return target?.data?.reference_data || EMPTY_ARRAY;
  });

  const cloOptions = useMemo(() => {
    const list = [];
    (rawCloData || []).forEach((co, coIdx) => {
      (co.clos || []).forEach((clo, cloIdx) => {
        if (!clo.id && !clo.content) return;
        list.push({
          label: `CLO${coIdx + 1}.${cloIdx + 1} - ${clo.content || "..."}`,
          value: clo.id,
        });
      });
    });
    return list;
  }, [rawCloData]);

  const assessmentOptions = useMemo(
    () =>
      (rawAssessmentData || []).map((g) => ({
        label: g.type_assessment?.name || `Đánh giá #${g.id}`,
        value: g.id,
      })),
    [rawAssessmentData],
  );

  const materialOptions = useMemo(
    () =>
      (rawMaterialData || []).map((m) => ({
        label: m.name || `Tài liệu #${m.id}`,
        value: m.id,
      })),
    [rawMaterialData],
  );

  useEffect(() => {
    TeachingActivityService.getScheduleGroups()
      .then((list) => setScheduleGroupOptions(list))
      .catch(console.error);
  }, []);

  useEffect(() => {
    if (scheduleGroupOptions.length === 0) return;

    const currentData =
      useSyllabusStore.getState().localBlocks[item.code]?.data
        ?.reference_data || [];

    const isFlatData =
      Array.isArray(currentData) &&
      currentData.length > 0 &&
      currentData[0].session_no !== undefined;

    const isAlreadyGrouped =
      Array.isArray(currentData) &&
      currentData.length === scheduleGroupOptions.length &&
      currentData.every(
        (g) => g?.schedule_group && Array.isArray(g?.teaching_sessions),
      );

    if (isAlreadyGrouped && hasInitializedRef.current) return;

    const syncedData = scheduleGroupOptions.map((sg) => {
      if (isFlatData) {
        const sessionsInGroup = currentData.filter(
          (session) =>
            String(session.schedule_group?.id || session.schedule_group_id) ===
            String(sg.id),
        );
        return {
          schedule_group: {id: sg.id, name: sg.name},
          teaching_sessions: sessionsInGroup,
        };
      }

      const existingGroup = Array.isArray(currentData)
        ? currentData.find(
            (entry) => String(entry?.schedule_group?.id) === String(sg.id),
          )
        : null;
      if (existingGroup) return existingGroup;

      return {
        schedule_group: {id: sg.id, name: sg.name},
        teaching_sessions: [],
      };
    });

    updateLocalBlock(item.code, {reference_data: syncedData});
    hasInitializedRef.current = true;
  }, [scheduleGroupOptions, item.code, updateLocalBlock]);

  const handleAddSession = (groupIdx) => {
    if (readOnly) return;
    const nextData = [...referenceData];
    const group = {...nextData[groupIdx]};
    const currentSessions = group.teaching_sessions || [];

    const dynamicActs = activityTypes.map((t, idx) => ({
      name: t.name,
      content: "",
      hours: 0,
      position: idx,
    }));

    const newSession = {
      session_no: getNextSessionNoInGroup(currentSessions),
      content: "",
      session_activities: dynamicActs,
      course_learning_outcomes: [],
      assessments: [],
      learning_materials: [],
    };

    const reindexedSessions = [...currentSessions, newSession].map(
      (s, idx) => ({...s, session_no: idx + 1}),
    );

    group.teaching_sessions = reindexedSessions;
    nextData[groupIdx] = group;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const handleUpdateSession = (groupIdx, sIdx, updatedSession) => {
    if (readOnly) return;
    const nextData = [...referenceData];
    const group = {...nextData[groupIdx]};
    const nextSessions = [...(group.teaching_sessions || [])];
    nextSessions[sIdx] = {...updatedSession, session_no: sIdx + 1};
    group.teaching_sessions = nextSessions;
    nextData[groupIdx] = group;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const [activeGroupIdx, setActiveGroupIdx] = useState(0);
  const [addGroupModalOpen, setAddGroupModalOpen] = useState(false);
  const [availableScheduleGroups, setAvailableScheduleGroups] = useState([]);
  const [selectedExistingGroupId, setSelectedExistingGroupId] = useState(null);
  const [newGroupName, setNewGroupName] = useState("");
  const [addingGroup, setAddingGroup] = useState(false);

  const handleOpenAddGroupModal = async () => {
    setSelectedExistingGroupId(null);
    setNewGroupName("");
    setAddGroupModalOpen(true);
    try {
      const allGroups = await TeachingActivityService.getScheduleGroups();
      setAvailableScheduleGroups(allGroups || []);
    } catch {
      setAvailableScheduleGroups([]);
    }
  };

  const handleConfirmAddGroup = async () => {
    const existingIds = new Set(
      (referenceData || []).map((g) => Number(g?.schedule_group?.id)),
    );

    if (selectedExistingGroupId) {
      const picked = availableScheduleGroups.find(
        (g) => Number(g.id) === Number(selectedExistingGroupId),
      );
      if (!picked || existingIds.has(Number(picked.id))) {
        message.warning("Nhóm lớp học này đã tồn tại trong đề cương.");
        return;
      }
      const nextData = [
        ...referenceData,
        {schedule_group: picked, teaching_sessions: []},
      ];
      updateLocalBlock(item.code, {reference_data: nextData});
      setActiveGroupIdx(nextData.length - 1);
      setAddGroupModalOpen(false);
      message.success(`Đã thêm nhóm "${picked.name}"`);
      return;
    }

    const trimmedName = newGroupName.trim();
    if (!trimmedName) {
      message.warning("Vui lòng chọn nhóm có sẵn hoặc nhập tên lớp học mới.");
      return;
    }

    try {
      setAddingGroup(true);
      const created = await TeachingActivityService.createScheduleGroup(trimmedName);
      const nextData = [
        ...referenceData,
        {schedule_group: created, teaching_sessions: []},
      ];
      updateLocalBlock(item.code, {reference_data: nextData});
      setActiveGroupIdx(nextData.length - 1);
      setAddGroupModalOpen(false);
      message.success(`Đã tạo và thêm nhóm "${created.name}"`);
    } catch (err) {
      console.error(err);
      message.error("Không thể tạo nhóm lớp học mới!");
    } finally {
      setAddingGroup(false);
    }
  };

  const handleRemoveSession = (groupIdx, sIdx) => {
    if (readOnly) return;
    const nextData = [...referenceData];
    const group = {...nextData[groupIdx]};
    group.teaching_sessions = (group.teaching_sessions || [])
      .filter((_, idx) => idx !== sIdx)
      .map((s, idx) => ({...s, session_no: idx + 1}));
    nextData[groupIdx] = group;
    updateLocalBlock(item.code, {reference_data: nextData});
  };

  const currentSyllabus = useSyllabusStore((state) => state.currentSyllabus);
  const creditInfo = currentSyllabus?.subject?.credit;
  const theoryCredits = Number(creditInfo?.number_theory || 0);
  const practiceCredits = Number(creditInfo?.number_practice || 0);
  const expectedTotalHours = theoryCredits * 15 + practiceCredits * 30;

  const {hoursByName, totalTeachingHours} = useMemo(
    () => computeScheduleHours(referenceData),
    [referenceData],
  );

  const hourDeviationPercent =
    expectedTotalHours > 0
      ? Math.round(
          (Math.abs(totalTeachingHours - expectedTotalHours) /
            expectedTotalHours) *
            100,
        )
      : 0;
  const isDeviationHigh = expectedTotalHours > 0 && hourDeviationPercent > 20;

  return (
    <div className="w-full flex flex-col gap-6">
      {expectedTotalHours > 0 && (
        <div
          className={`p-4 rounded-xl border shadow-sm ${
            isDeviationHigh
              ? "bg-amber-50/70 border-amber-200"
              : "bg-blue-50/50 border-blue-100"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-gray-700 flex items-center gap-2">
                <span>Định mức giờ giảng dạy (Quy định BR-05)</span>
                {isDeviationHigh ? (
                  <span className="text-[11px] bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-semibold">
                    Lệch {hourDeviationPercent}% (&gt;20%)
                  </span>
                ) : (
                  <span className="text-[11px] bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-semibold">
                    Khớp định mức (±{hourDeviationPercent}%)
                  </span>
                )}
              </div>
              <div className="text-xs text-gray-500 mt-1">
                Số tín chỉ: {theoryCredits} LT + {practiceCredits} TH | Định mức
                quy định: <strong>{expectedTotalHours} giờ</strong>
              </div>
            </div>
            <div className="flex items-center gap-4 text-xs font-medium text-[#374151] flex-wrap">
              {activityTypes.map((t, idx) => {
                const meta = resolveActivityMeta(t.name);
                return (
                  <Tooltip key={`${t.name}_${idx}`} title={t.name}>
                    <span className="text-[#4b5563]">
                      {meta.shortLabel}:{" "}
                      <strong className="text-[#1f2937]">
                        {hoursByName[normalizeName(t.name)] || 0}h
                      </strong>
                    </span>
                  </Tooltip>
                );
              })}
              <span className="text-[#1f2937] font-semibold bg-white px-2.5 py-1 rounded-md border border-gray-200 shadow-xs">
                Tổng: {totalTeachingHours}h / {expectedTotalHours}h
              </span>
            </div>
          </div>
          {isDeviationHigh && (
            <WarningAlert
              compact
              message={`Cảnh báo BR-05: Tổng số giờ giảng dạy (${totalTeachingHours}h) đang lệch quá 20% so với định mức tín chỉ (${expectedTotalHours}h). Vui lòng điều chỉnh số giờ của các buổi học cho phù hợp.`}
              className="mt-2"
            />
          )}
        </div>
      )}
      {referenceData.length > 0 ? (
        <ScheduleGroupCard
          key={
            referenceData[Math.min(activeGroupIdx, referenceData.length - 1)]
              ?.schedule_group?.id ||
            `g_${Math.min(activeGroupIdx, referenceData.length - 1)}`
          }
          group={
            referenceData[Math.min(activeGroupIdx, referenceData.length - 1)]
          }
          groupIdx={Math.min(activeGroupIdx, referenceData.length - 1)}
          allGroups={referenceData}
          activeGroupIdx={Math.min(activeGroupIdx, referenceData.length - 1)}
          onSelectGroup={setActiveGroupIdx}
          onOpenAddGroupModal={handleOpenAddGroupModal}
          cloOptions={cloOptions}
          assessmentOptions={assessmentOptions}
          materialOptions={materialOptions}
          activityTypes={activityTypes}
          readOnly={readOnly}
          onAddSession={() =>
            handleAddSession(
              Math.min(activeGroupIdx, referenceData.length - 1),
            )
          }
          onUpdateSession={(sIdx, updated) =>
            handleUpdateSession(
              Math.min(activeGroupIdx, referenceData.length - 1),
              sIdx,
              updated,
            )
          }
          onRemoveSession={(sIdx) =>
            handleRemoveSession(
              Math.min(activeGroupIdx, referenceData.length - 1),
              sIdx,
            )
          }
        />
      ) : (
        <div className="bg-white border border-[#e2e8f0] rounded-[10px] py-10 text-center flex flex-col items-center gap-3">
          <span className="text-[13px] text-[#6b7280]">
            Chưa có nhóm lớp học nào được thiết lập.
          </span>
          {!readOnly && (
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={handleOpenAddGroupModal}
              className="rounded-lg font-medium"
            >
              Thêm lớp học
            </Button>
          )}
        </div>
      )}

      <Modal
        title="Thêm nhóm lớp học mới"
        open={addGroupModalOpen}
        onCancel={() => setAddGroupModalOpen(false)}
        onOk={handleConfirmAddGroup}
        confirmLoading={addingGroup}
        okText="Thêm lớp học"
        cancelText="Hủy"
      >
        <div className="flex flex-col gap-4 py-2">
          <div>
            <div className="text-[12px] font-semibold text-[#374151] mb-1.5">
              Chọn từ danh sách lớp có sẵn
            </div>
            <Select
              allowClear
              placeholder="Chọn nhóm lớp (VD: Lớp buổi tối, Thực hành...)"
              className="w-full"
              value={selectedExistingGroupId}
              onChange={(val) => {
                setSelectedExistingGroupId(val || null);
                if (val) setNewGroupName("");
              }}
              options={availableScheduleGroups
                .filter(
                  (g) =>
                    !(referenceData || []).some(
                      (rg) => Number(rg?.schedule_group?.id) === Number(g.id),
                    ),
                )
                .map((g) => ({label: g.name, value: g.id}))}
            />
          </div>

          <div>
            <div className="text-[12px] font-semibold text-[#374151] mb-1.5">
              Hoặc tạo tên lớp học mới
            </div>
            <Input
              placeholder="VD: Lớp buổi tối, Lớp chất lượng cao..."
              value={newGroupName}
              onChange={(e) => {
                setNewGroupName(e.target.value);
                if (e.target.value) setSelectedExistingGroupId(null);
              }}
              onPressEnter={handleConfirmAddGroup}
            />
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default memo(TeachingSessionEditor);
