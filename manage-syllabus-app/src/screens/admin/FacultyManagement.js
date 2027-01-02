import React from "react";
import { Form, Input } from "antd";
import { endpoints } from "../../config/Apis";
import CleanInput from "../../components/common/CleanInput";
import { createCrudService } from "../../services/crud";
import { useCrudManagement } from "../../hooks/crud";
import { AdminCrudPage } from "../../components/admin/crud";

const facultyService = createCrudService({
  listEndpoint: endpoints["faculties"],
  detailEndpoint: endpoints["update-faculty"],
});

const COLUMNS = [
  {
    title: "Tên Khoa",
    dataIndex: "name",
    key: "name",
    render: (name) => <span>{name}</span>,
  },
];

const FacultyManagement = () => {
  const crud = useCrudManagement({
    service: facultyService,
    loadErrorText: "Lỗi tải danh sách Khoa",
  });

  return (
    <AdminCrudPage
      title="Quản lý Khoa"
      addButtonLabel="Thêm Khoa"
      searchPlaceholder="Tìm kiếm khoa theo tên..."
      totalLabel="khoa"
      modalCreateTitle="Thêm Khoa"
      modalEditTitle="Sửa Khoa"
      crud={crud}
      columns={COLUMNS}
      disableDelete
      tableScrollX={550}
      renderFormFields={() => (
        <>
          <Form.Item name="id" hidden>
            <Input />
          </Form.Item>
          <Form.Item
            name="name"
            label="Tên Khoa"
            rules={[{ required: true, message: "Vui lòng nhập tên khoa" }]}
          >
            <CleanInput placeholder="Nhập tên khoa..." />
          </Form.Item>
        </>
      )}
    />
  );
};

export default FacultyManagement;
