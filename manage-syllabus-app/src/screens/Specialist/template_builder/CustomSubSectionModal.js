import React, { useState, useEffect, useMemo } from "react";
import { Modal, Form, Input, Select, Button, Tag, Empty, message } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { authApis, endpoints } from "../../../config/Apis";
import { getApiErrorMessage } from "../../../utils/apiMessage";
import TableSchemaBuilder from "../TableSchemaBuilder";

const SYSTEM_REFERENCE_CATALOG = [
  {
    code: "credit",
    defaultName: "Số tín chỉ/Credits",
    description: "Bảng phân bổ tín chỉ (Tổng số, Lý thuyết, Thực hành, Tự học).",
  },
  {
    code: "lecturer_info",
    defaultName: "Phụ trách môn học-Administration of the course",
    description: "Thông tin Khoa/Bộ môn, Giảng viên phụ trách, Email, Phòng làm việc.",
  },
  {
    code: "requirement_subject",
    defaultName: "Môn học điều kiện/Requirements",
    description: "Bảng môn tiên quyết, môn học trước và môn song hành.",
  },
  {
    code: "objective_outcomes",
    defaultName: "Mục tiêu môn học/Course objectives",
    description: "Bảng Mục tiêu môn học (CO), mô tả và chuẩn đầu ra CTĐT (PLOs).",
  },
  {
    code: "course_learning_outcomes",
    defaultName: "Chuẩn đầu ra (CĐR) môn học – Course learning outcomes (CLOs)",
    description: "Bảng chuẩn đầu ra môn học (CLOs) kèm ma trận tích hợp CLO × PLO.",
  },
  {
    code: "learning_material",
    defaultName: "Học liệu – Textbooks and materials",
    description: "Danh sách Giáo trình, Tài liệu tham khảo và Phần mềm.",
  },
  {
    code: "assessment_method",
    defaultName: "Đánh giá môn học",
    description: "Bảng thành phần đánh giá, bài đánh giá, thời điểm, CLOs và tỷ lệ %.",
  },
  {
    code: "teaching_sessions",
    defaultName: "Kế hoạch giảng dạy",
    description: "Bảng lịch trình buổi học, nội dung, hoạt động giảng dạy và tài liệu.",
  },
];

const SUB_TYPE_OPTIONS = [
  { value: "text", label: "Text" },
  { value: "selection", label: "Selection" },
  { value: "table", label: "Table (Schema)" },
];

const DEFAULT_TABLE_SCHEMA = {
  firstColumnHeader: "Tiêu đề hàng",
  columns: [
    { id: "c_1", headerName: "Cột 1", field: "c_1" },
    { id: "c_2", headerName: "Cột 2", field: "c_2" },
    { id: "c_3", headerName: "Cột 3", field: "c_3" },
  ],
  rows: [
    { id: "r_1", rowTitle: "Hàng 1", customHeight: 60, c_1: "", c_2: "", c_3: "" },
    { id: "r_2", rowTitle: "Hàng 2", customHeight: 60, c_1: "", c_2: "", c_3: "" },
    { id: "r_3", rowTitle: "Hàng 3", customHeight: 60, c_1: "", c_2: "", c_3: "" },
  ],
};

/**
 * Modal thêm tiểu mục tùy chỉnh (văn bản, danh mục lựa chọn hoặc bảng tùy biến) vào một phần lớn.
 */
const CustomSubSectionModal = ({
  isOpen,
  onClose,
  onAdd,
  attributeGroups = [],
  existingCodes = [],
  sectionId,
  currentLength,
}) => {
  const [form] = Form.useForm();
  const selectedType = Form.useWatch("type", form);
  const [activeTab, setActiveTab] = useState("custom");
  const [groupsList, setGroupsList] = useState(attributeGroups);
  const [quickModalOpen, setQuickModalOpen] = useState(false);
  const [quickName, setQuickName] = useState("");
  const [quickValues, setQuickValues] = useState("");
  const [creatingQuick, setCreatingQuick] = useState(false);

  const availableReferences = useMemo(() => {
    const existingSet = new Set((existingCodes || []).map((c) => String(c || "").trim()));
    return SYSTEM_REFERENCE_CATALOG.filter((item) => !existingSet.has(item.code));
  }, [existingCodes]);

  useEffect(() => {
    setGroupsList(attributeGroups);
  }, [attributeGroups]);

  useEffect(() => {
    if (!isOpen) return;
    setActiveTab("custom");
  }, [isOpen]);

  const handleAddSystemReference = (item) => {
    const newSubSection = {
      id: `ref_sub_${Date.now()}`,
      code: item.code,
      type: "reference",
      name: item.defaultName,
      position: currentLength + 1,
    };
    onAdd(sectionId, newSubSection);
    message.success(`Đã thêm mục hệ thống "${item.defaultName}".`);
    onClose();
  };

  const handleQuickCreate = async () => {
    const name = quickName.trim();
    if (!name) {
      message.warning("Vui lòng nhập tên nhóm danh mục!");
      return;
    }
    setCreatingQuick(true);
    try {
      const vals = quickValues.split("\n").map((v) => v.trim()).filter(Boolean);
      const res = await authApis().post(endpoints["attribute-groups"], {
        name,
        values: vals,
      });
      message.success(`Đã tạo nhóm "${name}" thành công!`);
      const newGroup = res.data;
      setGroupsList((prev) => [...prev, newGroup]);
      form.setFieldValue("attribute_group_id", newGroup.id);
      setQuickModalOpen(false);
      setQuickName("");
      setQuickValues("");
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi tạo nhóm danh mục!"));
    } finally {
      setCreatingQuick(false);
    }
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      const timestamp = Date.now();
      const code = `CUSTOM_${values.type.toUpperCase()}_${timestamp}`;

      const newSubSection = {
        id: `custom_sub_${timestamp}`,
        code,
        type: values.type,
        name: values.place_holder,
        place_holder: values.place_holder,
        position: currentLength + 1,
        ...(values.type === "text" && {
          display_mode: "textarea",
        }),
        ...(values.type === "selection" && {
          attribute_group_id: values.attribute_group_id,
        }),
        ...(values.type === "table" && { table_schema: values.table_schema }),
      };

      onAdd(sectionId, newSubSection);
      onClose();
      form.resetFields();
    } catch {
      return;
    }
  };

  return (
    <Modal
      title={
        <span className="text-[18px] font-bold text-[#1f2937]">
          Thêm Tiểu mục &amp; Thiết kế Bảng động
        </span>
      }
      open={isOpen}
      onCancel={onClose}
      destroyOnHidden
      width={activeTab === "custom" && selectedType === "table" ? 1000 : 660}
      footer={
        <div className="flex items-center justify-end gap-2 pt-2">
          <Button onClick={onClose} className="h-9 px-4 rounded-[8px] font-medium">
            Đóng
          </Button>
          {activeTab === "custom" && (
            <Button
              type="primary"
              onClick={handleSubmit}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Thêm tiểu mục
            </Button>
          )}
        </div>
      }
    >
      <div className="flex items-center gap-2 mt-3 mb-4">
        <button
          type="button"
          onClick={() => setActiveTab("custom")}
          className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
            activeTab === "custom"
              ? "bg-[#1890ff] text-white font-semibold"
              : "bg-white text-[#374151] font-medium hover:text-[#1890ff]"
          }`}
          style={{
            border: activeTab === "custom" ? "1px solid #1890ff" : "1px solid #e2e8f0",
          }}
        >
          Tạo tiểu mục mới
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("system")}
          className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none inline-flex items-center gap-2 ${
            activeTab === "system"
              ? "bg-[#1890ff] text-white font-semibold"
              : "bg-white text-[#374151] font-medium hover:text-[#1890ff]"
          }`}
          style={{
            border: activeTab === "system" ? "1px solid #1890ff" : "1px solid #e2e8f0",
          }}
        >
          <span>Mục hệ thống có sẵn</span>
          <span
            className={`px-1.5 py-0.5 rounded-[6px] text-[11px] leading-none ${
              activeTab === "system"
                ? "bg-white/20 text-white"
                : "bg-[#eff6ff] text-[#1890ff]"
            }`}
          >
            {availableReferences.length}
          </span>
        </button>
      </div>

      {activeTab === "system" ? (
        <div className="flex flex-col gap-2.5 max-h-[380px] overflow-y-auto pr-1">
          {availableReferences.length === 0 ? (
            <div className="py-8">
              <Empty description="Tất cả tiểu mục hệ thống đã có mặt trong biểu mẫu này." />
            </div>
          ) : (
            availableReferences.map((item) => (
              <div
                key={item.code}
                className="px-4 py-3 rounded-[10px] bg-white hover:bg-[#f8fafc] flex items-center justify-between gap-3 transition-colors"
                style={{ border: "1px solid #e2e8f0" }}
              >
                <div className="min-w-0 flex flex-col gap-0.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-[14px] text-[#1f2937]">
                      {item.defaultName}
                    </span>
                    <Tag color="blue" className="m-0 text-[11px] rounded-[6px]">
                      {item.code}
                    </Tag>
                  </div>
                  <span className="text-[12px] text-[#6b7280]">
                    {item.description}
                  </span>
                </div>
                <Button
                  type="primary"
                  size="small"
                  icon={<PlusOutlined />}
                  onClick={() => handleAddSystemReference(item)}
                  className="rounded-[6px] shrink-0 font-medium"
                >
                  Thêm
                </Button>
              </div>
            ))
          )}
        </div>
      ) : (
      <Form
        form={form}
        layout="vertical"
        initialValues={{ type: "text" }}
      >
        <Form.Item
          name="place_holder"
          label={
            <span className="text-[13px] font-semibold text-[#1f2937]">
              Tên tiểu mục mới
            </span>
          }
          rules={[{ required: true, message: "Vui lòng nhập tên tiểu mục!" }]}
        >
          <Input
            placeholder="VD: Yêu cầu về cơ sở vật chất & phòng máy..."
            className="h-10 rounded-[8px] text-[13px]"
          />
        </Form.Item>

        <Form.Item
          name="type"
          label={
            <span className="text-[13px] font-semibold text-[#1f2937]">
              Loại dữ liệu
            </span>
          }
          rules={[{ required: true, message: "Vui lòng chọn loại dữ liệu!" }]}
        >
          <div className="flex flex-wrap items-center gap-2">
            {SUB_TYPE_OPTIONS.map((opt) => {
              const isSelected = (selectedType || "text") === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => form.setFieldValue("type", opt.value)}
                  className={`px-4 py-2 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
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
        </Form.Item>

        {selectedType === "selection" && (
          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] p-4 mb-2">
            <Form.Item
              name="attribute_group_id"
              className="mb-0"
              label={
                <div className="flex items-center justify-between w-full gap-4">
                  <span className="text-[13px] font-semibold text-[#1f2937]">
                    Nguồn dữ liệu danh mục
                  </span>
                  <Button
                    type="link"
                    size="small"
                    icon={<PlusOutlined />}
                    onClick={() => setQuickModalOpen(true)}
                    className="p-0 h-auto text-[12px] font-medium"
                  >
                    Tạo nhóm mới
                  </Button>
                </div>
              }
              rules={[{ required: true, message: "Vui lòng chọn danh mục!" }]}
            >
              <Select
                placeholder="Chọn danh mục hệ thống..."
                className="w-full"
                size="large"
              >
                {groupsList.map((g) => (
                  <Select.Option key={g.id} value={g.id}>
                    {g.name}
                  </Select.Option>
                ))}
              </Select>
            </Form.Item>
          </div>
        )}

        {selectedType === "table" && (
          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] p-4">
            <div className="text-[13px] font-bold text-[#1890ff] mb-2">
              TableSchemaBuilder (Thiết kế Bảng động):
            </div>
            <Form.Item
              name="table_schema"
              className="mb-0"
              initialValue={DEFAULT_TABLE_SCHEMA}
            >
              <TableSchemaBuilder />
            </Form.Item>
          </div>
        )}
      </Form>
      )}

      <Modal
        title={
          <span className="text-[16px] font-bold text-[#1f2937]">
            Tạo nhanh nhóm danh mục lựa chọn
          </span>
        }
        open={quickModalOpen}
        onOk={handleQuickCreate}
        onCancel={() => setQuickModalOpen(false)}
        confirmLoading={creatingQuick}
        okText="Tạo & Chọn"
        cancelText="Hủy"
        destroyOnHidden
      >
        <div className="py-2 flex flex-col gap-3">
          <div>
            <label className="block text-[13px] font-semibold text-[#1f2937] mb-1">
              Tên nhóm danh mục <span className="text-red-500">*</span>
            </label>
            <Input
              placeholder="VD: Hình thức thực tập..."
              value={quickName}
              onChange={(e) => setQuickName(e.target.value)}
              className="h-9 rounded-[8px]"
            />
          </div>
          <div>
            <label className="block text-[13px] font-semibold text-[#1f2937] mb-1">
              Các giá trị tùy chọn (Mỗi dòng 1 giá trị)
            </label>
            <Input.TextArea
              rows={4}
              placeholder={"VD:\nTrực tiếp tại doanh nghiệp\nLàm việc từ xa (Remote)\nTại phòng thí nghiệm"}
              value={quickValues}
              onChange={(e) => setQuickValues(e.target.value)}
              className="rounded-[8px]"
            />
          </div>
        </div>
      </Modal>
    </Modal>
  );
};

export default CustomSubSectionModal;
