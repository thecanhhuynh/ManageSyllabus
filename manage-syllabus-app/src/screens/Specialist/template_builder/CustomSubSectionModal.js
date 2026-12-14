import React, { useState, useEffect } from "react";
import { Modal, Form, Input, Select, Button, message } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { authApis, endpoints } from "../../../config/Apis";
import { getApiErrorMessage } from "../../../utils/apiMessage";
import TableSchemaBuilder from "../TableSchemaBuilder";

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
  sectionId,
  currentLength,
}) => {
  const [form] = Form.useForm();
  const selectedType = Form.useWatch("type", form);
  const [groupsList, setGroupsList] = useState(attributeGroups);
  const [quickModalOpen, setQuickModalOpen] = useState(false);
  const [quickName, setQuickName] = useState("");
  const [quickValues, setQuickValues] = useState("");
  const [creatingQuick, setCreatingQuick] = useState(false);

  useEffect(() => {
    setGroupsList(attributeGroups);
  }, [attributeGroups]);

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
      width={selectedType === "table" ? 1000 : 620}
      footer={
        <div className="flex items-center justify-end gap-2 pt-2">
          <Button onClick={onClose} className="h-9 px-4 rounded-[8px] font-medium">
            Hủy
          </Button>
          <Button
            type="primary"
            onClick={handleSubmit}
            className="h-9 px-4 rounded-[8px] font-medium"
          >
            Thêm tiểu mục
          </Button>
        </div>
      }
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{ type: "text" }}
        className="mt-4"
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
