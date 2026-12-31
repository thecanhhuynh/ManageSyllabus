import React from "react";
import { Form } from "antd";
import { endpoints } from "../../config/Apis";
import CleanInput from "../../components/common/CleanInput";
import { createCrudService } from "../../services/crud";
import { useCrudManagement } from "../../hooks/crud";
import { AdminCrudPage } from "../../components/admin/crud";

const ploService = createCrudService({
  listEndpoint: endpoints["programme-learning-outcomes"],
});

const COLUMNS = [
  { title: "Mã chuẩn đầu ra (PLO)", dataIndex: "name", key: "name", width: 180 },
  { title: "Mô tả", dataIndex: "description", key: "description", width: 380 },
];

const validateUniquePloName = (values, items) => {
  const cleanName = (values.name || "").trim().toLowerCase();
  const isDuplicate = items.some(
    (item) =>
      item.id !== values.id &&
      (item.name || "").trim().toLowerCase() === cleanName,
  );
  if (isDuplicate) {
    return `Chuẩn đầu ra "${values.name}" đã tồn tại trong danh sách!`;
  }
  return null;
};

const ProgrammeLearningOutcomeManagement = () => {
  const crud = useCrudManagement({
    service: ploService,
    loadErrorText: "Lỗi tải danh sách chuẩn đầu ra",
    validateBeforeSave: validateUniquePloName,
  });

  return (
    <AdminCrudPage
      title="Quản lý Chuẩn đầu ra chương trình (PLO)"
      addButtonLabel="Thêm chuẩn đầu ra"
      searchPlaceholder="Tìm kiếm chuẩn đầu ra chương trình (PLO)..."
      totalLabel="chuẩn đầu ra"
      modalCreateTitle="Thêm chuẩn đầu ra"
      modalEditTitle="Sửa chuẩn đầu ra"
      crud={crud}
      columns={COLUMNS}
      tableScrollX={730}
      renderFormFields={() => (
        <>
          <Form.Item name="id" hidden />
          <Form.Item
            name="name"
            label="Mã chuẩn đầu ra (PLO)"
            rules={[
              { required: true, message: "Vui lòng nhập mã chuẩn đầu ra" },
              {
                pattern: /^[A-Za-z0-9._-]+$/,
                message:
                  "Mã chuẩn đầu ra chỉ gồm chữ, số, dấu chấm, gạch nối hoặc gạch dưới (VD: PLO1, PLO1.1)",
              },
            ]}
          >
            <CleanInput placeholder="VD: PLO1 hoặc PLO1.1" />
          </Form.Item>
          <Form.Item
            name="description"
            label="Mô tả chi tiết"
            rules={[{ required: true, message: "Vui lòng nhập mô tả" }]}
          >
            <CleanInput.TextArea rows={4} placeholder="Nhập mô tả chi tiết..." />
          </Form.Item>
        </>
      )}
    />
  );
};

export default ProgrammeLearningOutcomeManagement;
