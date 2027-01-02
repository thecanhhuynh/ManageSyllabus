import React, { useEffect, useState, useCallback, useMemo } from "react";
import { Form, message } from "antd";
import { endpoints } from "../../config/Apis";
import CleanInput from "../../components/common/CleanInput";
import LazySelect from "../../components/common/LazySelect";
import { createCrudService } from "../../services/crud";
import { useCrudManagement } from "../../hooks/crud";
import { AdminCrudPage } from "../../components/admin/crud";

const majorService = createCrudService({
  listEndpoint: endpoints["majors"],
  detailEndpoint: endpoints["update-major"],
});

const facultyLookupService = createCrudService({
  listEndpoint: endpoints["faculties"],
});

const COLUMNS = [
  { title: "Tên chuyên ngành", dataIndex: "name", key: "name", width: 220 },
  { title: "Mã chuyên ngành", dataIndex: "code", key: "code", width: 140 },
  {
    title: "Khoa",
    dataIndex: "faculty",
    key: "faculty",
    width: 180,
    render: (faculty) => (faculty ? faculty.name : "Chưa cập nhật"),
  },
];

const MajorManagement = () => {
  const [faculties, setFaculties] = useState([]);
  const [facultyFilter, setFacultyFilter] = useState(null);

  useEffect(() => {
    facultyLookupService
      .list(1, "")
      .then((res) => setFaculties(res.items))
      .catch(() => message.error("Lỗi tải danh sách Khoa"));
  }, []);

  const extraFilters = useMemo(() => ({ faculty: facultyFilter }), [facultyFilter]);

  const mapRecordToForm = useCallback(
    (record) => ({ ...record, faculty: record.faculty?.id }),
    [],
  );

  const transformPayload = useCallback(
    (values) => {
      const faculty = faculties.find((f) => f.id === values.faculty);
      return {
        id: values.id,
        name: values.name,
        code: values.code,
        faculty: faculty ? { id: faculty.id, name: faculty.name } : values.faculty,
      };
    },
    [faculties],
  );

  const crud = useCrudManagement({
    service: majorService,
    extraFilters,
    loadErrorText: "Lỗi tải danh sách chuyên ngành",
    mapRecordToForm,
    transformPayload,
  });

  return (
    <AdminCrudPage
      title="Quản lý Chuyên ngành"
      addButtonLabel="Thêm chuyên ngành"
      searchPlaceholder="Tìm kiếm chuyên ngành theo tên..."
      totalLabel="chuyên ngành"
      modalCreateTitle="Thêm chuyên ngành"
      modalEditTitle="Sửa chuyên ngành"
      crud={crud}
      columns={COLUMNS}
      tableScrollX={740}
      extraFilters={
        <LazySelect
          endpoint={endpoints["faculties"]}
          placeholder="Lọc theo Khoa"
          allowClear
          style={{ width: 220 }}
          value={facultyFilter}
          onChange={setFacultyFilter}
        />
      }
      renderFormFields={() => (
        <>
          <Form.Item name="id" hidden />
          <Form.Item
            name="code"
            label="Mã chuyên ngành"
            rules={[
              { required: true, message: "Vui lòng nhập mã chuyên ngành" },
              {
                pattern: /^[A-Z0-9_-]{2,20}$/,
                message:
                  "Mã chuyên ngành chỉ gồm chữ in hoa, số, gạch nối hoặc gạch dưới (2-20 ký tự)",
              },
            ]}
          >
            <CleanInput placeholder="VD: CNTT, KHMT, HTTT" />
          </Form.Item>
          <Form.Item
            name="name"
            label="Tên chuyên ngành"
            rules={[{ required: true, message: "Vui lòng nhập tên chuyên ngành" }]}
          >
            <CleanInput placeholder="Nhập tên chuyên ngành..." />
          </Form.Item>
          <Form.Item
            name="faculty"
            label="Khoa"
            rules={[{ required: true, message: "Vui lòng chọn khoa" }]}
          >
            <LazySelect endpoint={endpoints["faculties"]} placeholder="Chọn khoa" />
          </Form.Item>
        </>
      )}
    />
  );
};

export default MajorManagement;
