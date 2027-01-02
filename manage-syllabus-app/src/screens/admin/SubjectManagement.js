import React, { useCallback } from "react";
import { Form, Input, InputNumber } from "antd";
import { endpoints } from "../../config/Apis";
import CleanInput from "../../components/common/CleanInput";
import { createCrudService } from "../../services/crud";
import { useCrudManagement } from "../../hooks/crud";
import { AdminCrudPage } from "../../components/admin/crud";

const subjectService = createCrudService({
  listEndpoint: endpoints["subjects"],
  detailEndpoint: endpoints["update-subject"],
});

const COLUMNS = [
  { title: "Mã môn", dataIndex: "code", key: "code", width: 140 },
  { title: "Tên môn học", dataIndex: "name", key: "name", width: 320 },
];

const validateSubjectCredits = (values) => {
  const theory = Number(values?.credit?.number_theory || 0);
  const practice = Number(values?.credit?.number_practice || 0);
  if (theory + practice <= 0) {
    return "Tổng số tín chỉ lý thuyết và thực hành phải lớn hơn 0!";
  }
  return null;
};

const SubjectManagement = () => {
  const crud = useCrudManagement({
    service: subjectService,
    loadErrorText: "Lỗi tải danh sách Môn học",
    validateBeforeSave: validateSubjectCredits,
  });

  const handleCreditChange = useCallback(
    (changedValues, allValues) => {
      if (!changedValues.credit) return;
      if (
        changedValues.credit.number_theory === undefined &&
        changedValues.credit.number_practice === undefined
      ) {
        return;
      }
      const theory = Number(allValues?.credit?.number_theory || 0);
      const practice = Number(allValues?.credit?.number_practice || 0);
      crud.form.setFieldsValue({
        credit: { hour_self_study: theory * 30 + practice * 15 },
      });
    },
    [crud.form],
  );

  return (
    <AdminCrudPage
      title="Quản lý Môn học"
      addButtonLabel="Thêm môn học"
      searchPlaceholder="Tìm kiếm môn học theo mã hoặc tên..."
      totalLabel="môn học"
      modalCreateTitle="Thêm môn học"
      modalEditTitle="Sửa môn học"
      modalWidth={600}
      crud={crud}
      columns={COLUMNS}
      showIndexColumn={false}
      disableDelete
      tableScrollX={600}
      onFormValuesChange={handleCreditChange}
      renderFormFields={() => (
        <>
          <Form.Item name="id" hidden>
            <Input />
          </Form.Item>
          <Form.Item name={["credit", "id"]} hidden>
            <Input />
          </Form.Item>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Form.Item
              name="code"
              label="Mã môn học"
              rules={[
                { required: true, message: "Vui lòng nhập mã môn học" },
                {
                  pattern: /^[A-Z0-9_-]{2,20}$/,
                  message:
                    "Mã môn chỉ gồm chữ in hoa, số, dấu gạch nối hoặc gạch dưới (2-20 ký tự)",
                },
              ]}
            >
              <CleanInput placeholder="VD: CS101, MATH_01" />
            </Form.Item>

            <Form.Item
              name="name"
              label="Tên môn học"
              rules={[{ required: true, message: "Vui lòng nhập tên môn học" }]}
            >
              <CleanInput placeholder="Nhập tên môn học..." />
            </Form.Item>
          </div>

          <div className="bg-gray-50 p-4 rounded-lg mt-2 border border-gray-100">
            <h3 className="text-sm font-bold text-gray-700 mb-4 uppercase">
              Thông tin tín chỉ
            </h3>
            <div className="grid grid-cols-3 gap-4">
              <Form.Item
                name={["credit", "number_theory"]}
                label="Lý thuyết"
                rules={[{ required: true, message: "Nhập số TC" }]}
              >
                <InputNumber className="w-full" min={0} placeholder="VD: 3" />
              </Form.Item>

              <Form.Item
                name={["credit", "number_practice"]}
                label="Thực hành"
                dependencies={[["credit", "number_theory"]]}
                rules={[
                  { required: true, message: "Nhập số TC" },
                  ({ getFieldValue }) => ({
                    validator() {
                      const t = Number(getFieldValue(["credit", "number_theory"]) || 0);
                      const p = Number(getFieldValue(["credit", "number_practice"]) || 0);
                      if (t + p <= 0) {
                        return Promise.reject(new Error("Tổng số TC phải > 0"));
                      }
                      return Promise.resolve();
                    },
                  }),
                ]}
              >
                <InputNumber className="w-full" min={0} placeholder="VD: 1" />
              </Form.Item>

              <Form.Item
                name={["credit", "hour_self_study"]}
                label="Giờ tự học"
                rules={[{ required: true, message: "Nhập số giờ" }]}
              >
                <InputNumber className="w-full" min={0} placeholder="VD: 90" />
              </Form.Item>
            </div>
          </div>
        </>
      )}
    />
  );
};

export default SubjectManagement;
