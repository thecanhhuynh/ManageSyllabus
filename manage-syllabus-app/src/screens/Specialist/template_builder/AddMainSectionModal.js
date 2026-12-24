import React from "react";
import { Modal, Form, Input, Button } from "antd";

/**
 * Modal thêm một Phần lớn (Main Section) mới vào cuối biểu mẫu đề cương.
 */
const AddMainSectionModal = ({ open, onClose, onAddSection, nextPosition }) => {
  const [form] = Form.useForm();

  const handleOk = async () => {
    try {
      const values = await form.validateFields();
      const timestamp = Date.now();
      const newSection = {
        id: `main_sec_${timestamp}`,
        code: `MAIN_${nextPosition}_${timestamp}`,
        name: values.name.trim(),
        position: nextPosition,
        sub_sections: [],
      };
      onAddSection(newSection);
      form.resetFields();
      onClose();
    } catch {
      return;
    }
  };

  return (
    <Modal
      title={
        <div className="flex flex-col gap-0.5">
          <span className="text-[18px] font-bold text-[#1f2937]">
            {`Thêm Phần lớn mới (Mục ${nextPosition})`}
          </span>
          <span className="text-[12px] font-normal text-[#6b7280]">
            Nhập tên phần lớn để thêm vào cấu trúc đề cương mẫu
          </span>
        </div>
      }
      open={open}
      onCancel={onClose}
      destroyOnHidden
      width={520}
      footer={
        <div className="flex items-center justify-end gap-2 pt-2">
          <Button onClick={onClose} className="h-9 px-4 rounded-[8px] font-medium">
            Hủy
          </Button>
          <Button
            type="primary"
            onClick={handleOk}
            className="h-9 px-4 rounded-[8px] font-medium"
          >
            Thêm phần lớn
          </Button>
        </div>
      }
    >
      <Form form={form} layout="vertical" className="mt-4">
        <Form.Item
          name="name"
          label={
            <span className="text-[13px] font-semibold text-[#1f2937]">
              Tên Phần lớn
            </span>
          }
          rules={[{ required: true, message: "Vui lòng nhập tên phần lớn!" }]}
          className="mb-2"
        >
          <Input
            placeholder="VD: THÔNG TIN CHUNG VỀ MÔN HỌC, MỤC TIÊU MÔN HỌC..."
            className="h-10 rounded-[8px] text-[13px]"
          />
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default AddMainSectionModal;
