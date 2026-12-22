import React, {
  forwardRef,
  useImperativeHandle,
  useRef,
  useState,
  useEffect,
} from "react";
import {Col, Form, Input, message, Row, Spin} from "antd";
import {authApis, endpoints} from "../../config/Apis";
import SubSectionRenderer from "../../components/syllabus_form/SubSectionRenderer";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import CustomColumnService from "../../services/customColumnService";

/**
 * Tìm số thứ tự buổi học bị trùng lặp đầu tiên trong một nhóm kế hoạch giảng dạy.
 * @param {Array<object>} sessions - Danh sách các buổi giảng dạy.
 * @returns {number|null} Số buổi bị trùng lặp hoặc null nếu hợp lệ.
 */
const findDuplicateInGroup = (sessions) => {
  const seenNos = new Set();
  for (const s of sessions || []) {
    const no = Number(s?.session_no);
    if (!no) continue;
    if (seenNos.has(no)) return no;
    seenNos.add(no);
  }
  return null;
};

/**
 * Kiểm tra các block kế hoạch giảng dạy đã thay đổi để phát hiện nhóm có số buổi bị trùng lặp.
 * @param {Array<object>} dirtyBlocks - Danh sách các block có thay đổi chưa lưu.
 * @returns {{groupName: string, duplicateNo: number}|null} Thông tin nhóm và số buổi trùng, hoặc null.
 */
const findDuplicateScheduleGroup = (dirtyBlocks) => {
  for (const block of dirtyBlocks) {
    const code = block.data.code || block.data.reference_type;
    if (code !== "teaching_sessions" && code !== "teaching_schedule") continue;
    const groups = block.data.reference_data || [];
    for (let idx = 0; idx < groups.length; idx += 1) {
      const grp = groups[idx];
      const dupNo = findDuplicateInGroup(grp?.teaching_sessions);
      if (!dupNo) continue;
      const groupName = grp?.schedule_group?.name || `Nhóm ${idx + 1}`;
      return {groupName, duplicateNo: dupNo};
    }
  }
  return null;
};

/**
 * Lưu toàn bộ giá trị cột tùy biến đang lưu trong store lên máy chủ cho đề cương hiện tại.
 * @param {string|number} syllabusId - ID của đề cương.
 */
const savePendingCustomValues = async (syllabusId) => {
  const customVals = useSyllabusStore.getState().customValues || {};
  const entries = Object.entries(customVals);
  if (entries.length === 0) return;

  const payload = entries.map(([key, val]) => {
    const hasRowKey = key.includes("_");
    const colId = hasRowKey ? key.split("_")[0] : key;
    const objectId = hasRowKey
      ? key.split("_").slice(1).join("_")
      : String(syllabusId);
    return {
      column_id: colId,
      object_id: objectId,
      value: String(val ?? ""),
    };
  });
  try {
    await CustomColumnService.saveCustomValues(syllabusId, payload);
  } catch (err) {
    console.warn("Lưu giá trị tùy biến ngầm thất bại:", err);
  }
};

/**
 * Biểu mẫu chỉnh sửa các tiểu mục thuộc một mục chính của đề cương, kèm kiểm tra ràng buộc và lưu delta.
 * @param {object} props - Thuộc tính component gồm syllabusId, mainSection và isApproved.
 */
const MainSectionForm = forwardRef(
  (
    {
      syllabusId,
      mainSection,
      sectionIndex = 0,
      isApproved = false,
      onSavingChange,
    },
    ref,
  ) => {
    const [form] = Form.useForm();
    const [isSaving, setIsSaving] = useState(false);
    const timerRef = useRef(null);
    const isMountedRef = useRef(true);

    useImperativeHandle(
      ref,
      () => ({
        submit: () => form.submit(),
      }),
      [form],
    );

    useEffect(() => {
      if (onSavingChange) onSavingChange(isSaving);
    }, [isSaving, onSavingChange]);

  const initValues = {
    sub_sections: mainSection.sub_sections,
  };

  /**
   * Kiểm tra hợp lệ trọng số đánh giá, số buổi giảng dạy và gửi dữ liệu các tiểu mục thay đổi lên máy chủ.
   */
  const handleSave = async () => {
    if (isApproved) {
      message.warning(
        "Đề cương đã được phê duyệt. Vui lòng liên hệ Lãnh đạo Khoa để yêu cầu chỉnh sửa.",
      );
      return;
    }

    try {
      setIsSaving(true);

      const {localBlocks, revision, markSaved} = useSyllabusStore.getState();
      console.log("Toàn bộ Local Blocks:", localBlocks);
      console.log("Main Section ID hiện tại:", mainSection.id);
      const dirtyBlocksInCard = Object.values(localBlocks).filter(
        (block) =>
          block.data.main_section_id === mainSection.id && block.isDirty,
      );

      if (dirtyBlocksInCard.length === 0) {
        console.log(
          "CẢNH BÁO: Không tìm thấy block nào khớp với Main Section ID này!",
        );
        message.info("Không có thay đổi nào cần lưu.");
        return;
      }

      const invalidAssessmentBlock = dirtyBlocksInCard.find((block) => {
        const code = block.data.code || block.data.reference_type;
        if (code !== "assessment_method") return false;
        const groups = block.data.reference_data || [];
        if (groups.length === 0) return false;
        const total = groups.reduce((sum, grp) => {
          const methods = grp?.assessment_methods || [];
          return (
            sum +
            methods.reduce((mSum, m) => mSum + (Number(m?.weight) || 0), 0)
          );
        }, 0);
        return total !== 100;
      });

      if (invalidAssessmentBlock) {
        message.error(
          "Tổng trọng số của phương pháp đánh giá phải bằng đúng 100%!",
        );
        return;
      }

      const negativeAssessmentBlock = dirtyBlocksInCard.find((block) => {
        const code = block.data.code || block.data.reference_type;
        if (code !== "assessment_method") return false;
        const groups = block.data.reference_data || [];
        return groups.some((grp) =>
          (grp?.assessment_methods || []).some(
            (m) => Number(m?.weight) < 0 || Number(m?.weight) > 100,
          ),
        );
      });

      if (negativeAssessmentBlock) {
        message.error(
          "Trọng số của từng phương pháp đánh giá phải từ 0% đến 100%!",
        );
        return;
      }

      const dupInfo = findDuplicateScheduleGroup(dirtyBlocksInCard);
      if (dupInfo) {
        message.error(
          `Kế hoạch giảng dạy (${dupInfo.groupName}) có số buổi bị trùng lặp: Buổi ${dupInfo.duplicateNo}. Vui lòng kiểm tra lại!`,
        );
        return;
      }
      const deltaSubSections = dirtyBlocksInCard.map((block) => {
        const {id, content, selected_values, table_schema, reference_data} =
          block.data;

        const slimData = {id};

        if (content !== undefined) slimData.content = content;
        if (selected_values !== undefined)
          slimData.selected_values = selected_values;
        if (table_schema !== undefined) slimData.table_schema = table_schema;
        if (reference_data !== undefined)
          slimData.reference_data = reference_data;

        return slimData;
      });
      const payload = {
        revision: revision,
        main_sections: [{id: mainSection.id, sub_sections: deltaSubSections}],
      };
      console.log(payload);
      console.log("Endpoint URL:", endpoints["syllabus-detail"](syllabusId));
      const res = await authApis().patch(
        endpoints["syllabus-detail"](syllabusId),
        payload,
      );
      if (res.status === 200) {
        message.success("Lưu thành công");
        const newRevision = res.data?.revision;
        const savedCodes = dirtyBlocksInCard.map((block) => block.data.code);
        markSaved(newRevision, savedCodes);
        if (mainSection?.sub_sections) {
          const savedCodeSet = new Set(savedCodes);
          mainSection.sub_sections.forEach((sub) => {
            if (savedCodeSet.has(sub.code)) {
              sub.requires_update = false;
            }
          });
        }
        await savePendingCustomValues(syllabusId);
      }
    } catch (error) {
      if (error.response?.status === 409) {
        message.error("Mục này đã bị thay đổi cấu trúc, vui lòng tải lại!");
      } else if (error.response?.data) {
        const errData = error.response.data;
        let errorMsg = errData.err_msg
          ? Array.isArray(errData.err_msg)
            ? errData.err_msg[0]
            : errData.err_msg
          : "Lỗi khi lưu";
        message.error(errorMsg);
      }
    } finally {
      if (isMountedRef.current) setIsSaving(false);
    }
  };

  const onFinish = (values) => {
    clearTimeout(timerRef.current);
    setIsSaving(true);
    timerRef.current = setTimeout(() => handleSave(values), 500);
  };

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      clearTimeout(timerRef.current);
      setIsSaving(false);
    };
  }, []);

  useEffect(() => {
    if (mainSection && mainSection.sub_sections) {
      form.setFieldsValue({
        sub_sections: mainSection.sub_sections,
      });
    }
  }, [mainSection, form]);

  return (
    <Spin spinning={isSaving} description="Đang lưu...">
      <Form
        form={form}
        layout="vertical"
        initialValues={initValues}
        onFinish={onFinish}
        requiredMark={false}
      >
        <div className="bg-white rounded-[12px] border border-[#e2e8f0] p-4">
          <div className="pb-2.5 mb-3.5 border-b border-[#e2e8f0]">
            <h2 className="text-[16px] font-bold text-[#1890ff] uppercase tracking-wide m-0">
              {sectionIndex + 1}. {mainSection.name}
            </h2>
          </div>

          <Row gutter={[12, 12]}>
            {mainSection.sub_sections?.map((subSection, subIndex) => (
              <Col span={24} key={subSection.id}>
                <Form.Item name={["sub_sections", subIndex, "id"]} hidden>
                  <Input />
                </Form.Item>

                <div className="bg-white rounded-[10px] border border-[#e2e8f0] p-3.5">
                  {subSection.name && (
                    <div className="text-[14px] font-semibold text-[#1f2937] mb-2">
                      {subSection.position}. {subSection.name}
                    </div>
                  )}

                  <div>
                    <SubSectionRenderer
                      item={subSection}
                      basePath={["sub_sections", subIndex]}
                      readOnly={isApproved}
                    />
                  </div>
                </div>
              </Col>
            ))}
          </Row>
        </div>
      </Form>
    </Spin>
  );
});

export default MainSectionForm;
