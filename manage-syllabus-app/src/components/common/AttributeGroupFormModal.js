import React, { useEffect, useState } from "react";
import { Button, Form, Input, Modal, Tag, message } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import { useSyllabusStore } from "../../store/useSyllabusStore";
import CleanInput from "./CleanInput";
import { cleanWhitespace } from "../../utils/stringUtils";
import { getApiErrorMessage } from "../../utils/apiMessage";

const AttributeGroupFormModal = ({
  open,
  record = null,
  onCancel,
  onSuccess,
  submitLabel = null,
}) => {
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const [draftValueInput, setDraftValueInput] = useState("");
  const [draftValues, setDraftValues] = useState([]);
  const [draftValuesError, setDraftValuesError] = useState("");

  useEffect(() => {
    if (!open) return;
    setDraftValueInput("");
    setDraftValues([]);
    setDraftValuesError("");
    if (record) {
      form.setFieldsValue({ name: record.name });
      return;
    }
    form.resetFields();
  }, [open, record, form]);

  const handleAddDraftValue = () => {
    const cleaned = cleanWhitespace(draftValueInput);
    if (!cleaned) return;
    const isDuplicate = draftValues.some(
      (item) => item.toLowerCase() === cleaned.toLowerCase(),
    );
    if (isDuplicate) {
      message.warning(`Giá trị "${cleaned}" đã có trong danh sách!`);
      return;
    }
    setDraftValues((prev) => [...prev, cleaned]);
    setDraftValueInput("");
    setDraftValuesError("");
  };

  const handleRemoveDraftValue = (targetVal) => {
    setDraftValues((prev) => prev.filter((item) => item !== targetVal));
  };

  const handleSave = async () => {
    try {
      const values = await form.validateFields();
      const name = cleanWhitespace(values.name);

      if (record) {
        setSaving(true);
        const res = await authApis().patch(
          endpoints["attribute-group-detail"](record.id),
          { name },
        );
        message.success("Cập nhật tên nhóm danh mục thành công!");
        useSyllabusStore.getState().invalidateSelectionDictionary();
        onSuccess?.(res?.data || { ...record, name });
        return;
      }

      if (draftValues.length === 0) {
        setDraftValuesError("Vui lòng thêm ít nhất 1 giá trị cho nhóm danh mục!");
        return;
      }

      setSaving(true);
      const res = await authApis().post(endpoints["attribute-groups"], {
        name,
        values: draftValues,
      });
      message.success(`Tạo nhóm danh mục "${name}" thành công!`);
      useSyllabusStore.getState().invalidateSelectionDictionary();
      onSuccess?.(res?.data);
    } catch (err) {
      if (err?.errorFields) return;
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi lưu nhóm danh mục!"));
    } finally {
      setSaving(false);
    }
  };

  const resolvedSubmitLabel =
    submitLabel || (record ? "Lưu thay đổi" : "Tạo nhóm");

  return (
    <Modal
      title={
        <span className="text-[18px] font-bold text-[#1f2937]">
          {record ? "Đổi tên nhóm danh mục" : "Tạo nhóm danh mục mới"}
        </span>
      }
      open={open}
      onCancel={onCancel}
      destroyOnHidden
      footer={
        <div className="flex items-center justify-end gap-2 pt-2">
          <Button onClick={onCancel}>Hủy</Button>
          <Button
            type="primary"
            loading={saving}
            onClick={handleSave}
            className="font-semibold"
          >
            {resolvedSubmitLabel}
          </Button>
        </div>
      }
    >
      <Form form={form} layout="vertical" className="mt-4">
        <Form.Item
          name="name"
          label={
            <span className="text-[13px] font-semibold text-[#1f2937]">
              Tên nhóm danh mục
            </span>
          }
          rules={[{ required: true, message: "Vui lòng nhập tên nhóm danh mục!" }]}
        >
          <CleanInput
            placeholder="VD: Hình thức giảng dạy, Thành phần kiến thức..."
            className="h-10 rounded-[8px]"
          />
        </Form.Item>

        {!record && (
          <div className="mb-2">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-[13px] font-semibold text-[#1f2937]">
                <span className="text-[#ef4444] mr-1">*</span>
                Giá trị danh mục
              </span>
              <span className="text-[12px] text-[#6b7280]">
                Đã thêm {draftValues.length} giá trị
              </span>
            </div>

            <div className="flex items-center gap-2 mb-3">
              <Input
                value={draftValueInput}
                onChange={(e) => setDraftValueInput(e.target.value)}
                onPressEnter={(e) => {
                  e.preventDefault();
                  handleAddDraftValue();
                }}
                placeholder="Nhập giá trị (VD: Trực tiếp tại lớp, Trực tuyến)..."
                className="h-10 rounded-[8px] flex-1"
              />
              <Button
                type="primary"
                size="large"
                icon={<PlusOutlined />}
                onClick={handleAddDraftValue}
                className="shrink-0"
              >
                Thêm
              </Button>
            </div>

            <div
              className="min-h-[104px] max-h-[180px] overflow-y-auto rounded-[8px] p-3 bg-[#f8fafc]"
              style={{
                border: draftValuesError
                  ? "1px solid #ef4444"
                  : "1px solid #e2e8f0",
              }}
            >
              {draftValues.length === 0 ? (
                <div className="h-[78px] flex items-center justify-center text-center text-[12px] text-[#9ca3af] px-2">
                  Chưa có giá trị nào. Nhập giá trị ở ô trên rồi bấm «Thêm».
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {draftValues.map((val) => (
                    <Tag
                      key={val}
                      closable
                      onClose={() => handleRemoveDraftValue(val)}
                      className="m-0 px-2.5 py-1 rounded-[6px] text-[13px] font-medium bg-[#eff6ff] text-[#1890ff] flex items-center gap-1"
                      style={{ border: "1px solid #93c5fd" }}
                    >
                      {val}
                    </Tag>
                  ))}
                </div>
              )}
            </div>

            {draftValuesError && (
              <div className="text-[12px] text-[#ef4444] mt-1.5">
                {draftValuesError}
              </div>
            )}
          </div>
        )}
      </Form>
    </Modal>
  );
};

export default AttributeGroupFormModal;
