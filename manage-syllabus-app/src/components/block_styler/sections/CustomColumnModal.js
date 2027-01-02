import React, { useEffect } from "react";
import { Modal, Form, Input, Select } from "antd";
import { COLUMN_TYPE_OPTIONS } from "../config/blockStyleConstants";

export const CustomColumnModal = ({
  open,
  editingColumn,
  levelOptions,
  isTextMode = false,
  onCancel,
  onSubmit,
}) => {
  const [form] = Form.useForm();
  const isNested = Boolean(levelOptions);

  useEffect(() => {
    if (!open) {
      form.resetFields();
      return;
    }
    if (editingColumn) {
      form.setFieldsValue({
        column_label: editingColumn.column_label,
        column_type: editingColumn.column_type,
        default_value: editingColumn.default_value,
        level: editingColumn.level || "root",
      });
      return;
    }
    form.setFieldsValue({
      column_label: "",
      column_type: "text",
      default_value: "",
      level: "root",
    });
  }, [open, editingColumn, form]);

  const handleFinish = (values) => {
    onSubmit(values);
    form.resetFields();
  };

  const modalTitle = editingColumn
    ? (isTextMode ? "Chỉnh sửa dòng thông tin" : "Chỉnh sửa cột tùy biến")
    : (isTextMode ? "Thêm dòng thông tin mới" : "Thêm cột tùy biến");
  const labelTitle = isTextMode ? "Tên dòng thông tin" : "Tên tiêu đề cột";
  const labelPlaceholder = isTextMode
    ? "VD: Số điện thoại, Giờ tiếp sinh viên..."
    : "VD: Số buổi, Ghi chú giảng viên...";

  return (
    <Modal
      title={modalTitle}
      open={open}
      onCancel={onCancel}
      onOk={() => form.submit()}
      okText={editingColumn ? "Cập nhật" : "Tạo"}
      cancelText="Hủy"
    >
      <Form form={form} layout="vertical" onFinish={handleFinish}>
        <Form.Item
          name="column_label"
          label={labelTitle}
          rules={[{ required: true, message: `Vui lòng nhập ${labelTitle.toLowerCase()}` }]}
        >
          <Input placeholder={labelPlaceholder} />
        </Form.Item>
        {isNested && (
          <Form.Item
            name="level"
            label="Cấp áp dụng trong bảng"
            initialValue="root"
            rules={[{ required: true, message: "Vui lòng chọn cấp áp dụng" }]}
          >
            <Select options={levelOptions} />
          </Form.Item>
        )}
        <Form.Item name="default_value" label="Giá trị mặc định">
          <Input placeholder="VD: 15, 0, Chưa có..." />
        </Form.Item>
        <Form.Item
          name="column_type"
          label="Kiểu dữ liệu"
          initialValue="text"
        >
          <Select options={COLUMN_TYPE_OPTIONS} />
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default CustomColumnModal;
