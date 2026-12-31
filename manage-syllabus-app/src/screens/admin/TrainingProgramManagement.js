import React, { useEffect, useState, useCallback, useMemo } from "react";
import { Button, Form, InputNumber, message } from "antd";
import { InfoOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import { endpoints } from "../../config/Apis";
import CleanInput from "../../components/common/CleanInput";
import LazySelect from "../../components/common/LazySelect";
import { createCrudService } from "../../services/crud";
import { useCrudManagement } from "../../hooks/crud";
import { AdminCrudPage } from "../../components/admin/crud";

const programService = createCrudService({
  listEndpoint: endpoints["training-programs"],
  detailEndpoint: endpoints["update-training-program"],
});

const majorLookupService = createCrudService({
  listEndpoint: endpoints["majors"],
});

const COLUMNS = [
  { title: "Tên chương trình", dataIndex: "name", key: "name", width: 240 },
  { title: "Năm học", dataIndex: "academic_year", key: "academic_year", width: 110 },
  {
    title: "Chuyên ngành",
    dataIndex: "major",
    key: "major",
    width: 180,
    render: (major) => (major ? major.name : "Chưa cập nhật"),
  },
  {
    title: "Khoa",
    key: "faculty",
    width: 180,
    render: (_, record) =>
      record.major?.faculty?.name ? record.major.faculty.name : "Chưa cập nhật",
  },
];

const validateUniqueProgramYear = (values, items) => {
  const isDuplicate = items.some(
    (p) =>
      p.id !== values.id &&
      (p.major?.id === values.major || p.major_id === values.major) &&
      Number(p.academic_year) === Number(values.academic_year),
  );
  if (isDuplicate) {
    return `Chuyên ngành này đã có Chương trình đào tạo cho năm học ${values.academic_year}!`;
  }
  return null;
};

const TrainingProgramManagement = () => {
  const nav = useNavigate();
  const [majors, setMajors] = useState([]);
  const [majorFilter, setMajorFilter] = useState(null);

  useEffect(() => {
    majorLookupService
      .list(1, "")
      .then((res) => setMajors(res.items))
      .catch(() => message.error("Lỗi tải danh sách Chuyên ngành"));
  }, []);

  const extraFilters = useMemo(() => ({ major: majorFilter }), [majorFilter]);

  const mapRecordToForm = useCallback(
    (record) => ({ ...record, major: record.major?.id }),
    [],
  );

  const transformPayload = useCallback(
    (values) => {
      const selectedMajor = majors.find((m) => m.id === values.major);
      return {
        name: values.name,
        academic_year: values.academic_year,
        major: selectedMajor || values.major,
        inherit_from_id: values.inherit_from_id || null,
      };
    },
    [majors],
  );

  const crud = useCrudManagement({
    service: programService,
    extraFilters,
    loadErrorText: "Lỗi tải danh sách CTDT",
    validateBeforeSave: validateUniqueProgramYear,
    mapRecordToForm,
    transformPayload,
  });

  return (
    <AdminCrudPage
      title="Quản lý Chương trình đào tạo"
      addButtonLabel="Thêm CTĐT"
      searchPlaceholder="Tìm kiếm chương trình theo tên hoặc năm học..."
      totalLabel="chương trình đào tạo"
      modalCreateTitle="Thêm chương trình đào tạo"
      modalEditTitle="Sửa chương trình đào tạo"
      crud={crud}
      columns={COLUMNS}
      actionColumnWidth={240}
      tableScrollX={910}
      extraFilters={
        <LazySelect
          endpoint={endpoints["majors"]}
          placeholder="Lọc theo Chuyên ngành"
          allowClear
          style={{ width: 250 }}
          value={majorFilter}
          onChange={setMajorFilter}
        />
      }
      renderExtraActions={(record) => (
        <Button
          type="text"
          size="small"
          icon={<InfoOutlined />}
          className="text-[#1890ff] hover:text-blue-700 hover:bg-blue-50 font-medium"
          onClick={() => nav(`/admin/training-programs/${record.id}/syllabuses`)}
        >
          Chi tiết
        </Button>
      )}
      renderFormFields={(_, editingId) => (
        <>
          <Form.Item name="id" hidden />
          <Form.Item
            name="name"
            label="Tên chương trình đào tạo"
            rules={[{ required: true, message: "Vui lòng nhập tên CTĐT" }]}
          >
            <CleanInput placeholder="VD: CTĐT-KHMT 2024..." />
          </Form.Item>

          <Form.Item
            name="academic_year"
            label="Năm học"
            rules={[
              { required: true, message: "Vui lòng nhập năm học" },
              {
                type: "number",
                min: 2000,
                max: 2100,
                message: "Năm học hợp lệ từ năm 2000 đến 2100",
              },
            ]}
          >
            <InputNumber
              style={{ width: "100%" }}
              min={2000}
              max={2100}
              placeholder="VD: 2026"
            />
          </Form.Item>

          <Form.Item
            name="major"
            label="Chuyên ngành"
            rules={[{ required: true, message: "Vui lòng chọn chuyên ngành" }]}
          >
            <LazySelect
              endpoint={endpoints["majors"]}
              placeholder="Chọn chuyên ngành"
              labelField={(m) => `${m.name} (${m.code})`}
            />
          </Form.Item>

          {!editingId && (
            <Form.Item
              name="inherit_from_id"
              label="Kế thừa đề cương từ CTĐT cũ (Tùy chọn)"
              tooltip="Nếu chọn, tất cả đề cương của CTĐT này sẽ được sao chép sang CTĐT mới"
            >
              <LazySelect
                endpoint={endpoints["training-programs"]}
                placeholder="Chọn CTĐT muốn kế thừa"
                labelField={(p) => `${p.name} - ${p.academic_year}`}
              />
            </Form.Item>
          )}
        </>
      )}
    />
  );
};

export default TrainingProgramManagement;
