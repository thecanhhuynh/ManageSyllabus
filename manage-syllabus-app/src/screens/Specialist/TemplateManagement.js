import React, {useEffect, useState} from "react";
import {
  Button,
  Modal,
  Form,
  Input,
  message,
  Pagination,
  Spin,
  Empty,
  Tooltip,
} from "antd";
import {
  EditOutlined,
  DeleteOutlined,
  PlusOutlined,
  ArrowLeftOutlined,
  CopyOutlined,
  CheckCircleOutlined,
  SearchOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import {authApis, endpoints, springApi} from "../../config/Apis";
import {getApiErrorMessage, getApiSuccessMessage} from "../../utils/apiMessage";
import {useNavigate} from "react-router-dom";
import CleanInput from "../../components/common/CleanInput";
import StatusTag from "../../components/common/StatusTag";
import {cleanFormData} from "../../utils/stringUtils";
import LazySelect from "../../components/common/LazySelect";

/**
 * Màn hình quản lý danh sách biểu mẫu đề cương theo thiết kế Figma (10 - Quản lý Biểu mẫu & Panel Nguồn tạo).
 */
const TemplateManagement = () => {
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState(null);
  const [searchText, setSearchText] = useState("");
  const [form] = Form.useForm();
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const nav = useNavigate();

  const loadTemplates = async (currentPage = 1, query = "") => {
    setLoading(true);
    try {
      let url = `${endpoints["templates"]}?page=${currentPage}`;
      if (query.trim()) {
        url += `&q=${encodeURIComponent(query.trim())}`;
      }
      const res = await authApis().get(url);
      if (res.status === 200) {
        const list = res.data.results || res.data || [];
        setTemplates(list);
        setTotal(
          typeof res.data.count === "number" ? res.data.count : list.length,
        );
        setPage(currentPage);
      }
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi tải danh sách đề cương mẫu."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      loadTemplates(1, searchText);
    }, 400);
    return () => clearTimeout(timer);
  }, [searchText]);

  const resetFormToCreate = () => {
    setEditingTemplate(null);
    form.resetFields();
    form.setFieldsValue({version: "v1.0"});
  };

  const handleStartEdit = (record) => {
    setEditingTemplate(record);
    form.setFieldsValue({
      id: record.id,
      name: record.name,
      version: record.version,
    });
  };

  const handleSave = async (rawValues) => {
    const values = cleanFormData(rawValues);
    try {
      if (values.id) {
        await authApis().patch(
          `${endpoints["templates"]}${values.id}/`,
          values,
        );
        message.success("Cập nhật thành công!");
      } else {
        const payload = {
          name: values.name,
          version: values.version,
          source_template_id: values.source_template_id,
        };
        await authApis().post(endpoints["templates"], payload);
        message.success("Tạo mới đề cương mẫu từ mẫu chuẩn thành công!");
      }
      resetFormToCreate();
      loadTemplates(page, searchText);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleDelete = async (id, record) => {
    if (Number(id) === 1) {
      message.warning("Không thể xóa đề cương mẫu gốc (ID = 1) dùng để kế thừa.");
      return;
    }
    const deleteCount = Number(record?.syllabuses_count ?? 0);
    Modal.confirm({
      title: "Xác nhận xóa Template",
      content: (
        <div className="space-y-2 mt-2 text-sm text-gray-600">
          <p>
            Bạn có chắc chắn muốn xóa mẫu{" "}
            <strong className="text-gray-900">
              {record?.name || `#${id}`}
              {record?.version ? ` (${record.version})` : ""}
            </strong>
            ?
          </p>
          {deleteCount > 0 ? (
            <p className="text-red-700 bg-red-50 p-2.5 rounded border border-red-200">
              Cảnh báo: Sẽ có <strong>{deleteCount} đề cương</strong> đang sử
              dụng mẫu này bị xóa vĩnh viễn và hệ thống sẽ gửi thông báo tới các
              giảng viên liên quan.
            </p>
          ) : (
            <p className="text-gray-500 bg-gray-50 p-2.5 rounded border border-gray-200">
              Hiện chưa có đề cương nào sử dụng mẫu này.
            </p>
          )}
        </div>
      ),
      okText: "Xóa",
      okType: "danger",
      cancelText: "Hủy",
      onOk: async () => {
        try {
          const res = await authApis().delete(`${endpoints["templates"]}${id}/`);
          message.success(getApiSuccessMessage(res, "Xóa thành công!"));
          loadTemplates(page, searchText);
        } catch (err) {
          message.error(getApiErrorMessage(err, "Lỗi khi xóa!"));
        }
      },
    });
  };

  const handleClone = async (id) => {
    try {
      const res = await authApis().post(endpoints["clone-templates"](id));
      message.success(getApiSuccessMessage(res, "Nhân bản đề cương mẫu thành công!"));
      loadTemplates(page, searchText);
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi khi nhân bản!"));
    }
  };

  const handlePublish = (id, record) => {
    const publishCount = Number(record?.publish_syllabuses_count ?? 0);
    Modal.confirm({
      title: (
        <span className="flex items-center gap-2 text-amber-600 font-bold">
          <WarningOutlined /> Xác nhận Ban hành Mẫu Đề cương
        </span>
      ),
      content: (
        <div className="space-y-2 mt-2 text-sm text-gray-600">
          <p>
            Bạn chuẩn bị ban hành mẫu{" "}
            <strong className="text-gray-900">
              {record?.name || `#${id}`} ({record?.version || ""})
            </strong>
            .
          </p>
          <p className="text-amber-700 bg-amber-50 p-2.5 rounded border border-amber-200">
            {publishCount > 0 ? (
              <>
                Hành động này sẽ nhân bản tạo mới{" "}
                <strong>{publishCount} đề cương</strong> từ mẫu gốc, gửi thông
                báo tới các giảng viên liên quan và không thể hoàn tác!
              </>
            ) : (
              "Hành động này sẽ ban hành mẫu đề cương chính thức (không có đề cương nào được nhân bản thêm) và không thể hoàn tác!"
            )}
          </p>
        </div>
      ),
      okText: "Ban hành ngay",
      cancelText: "Hủy",
      okButtonProps: {className: "bg-green-600 hover:bg-green-700"},
      onOk: async () => {
        try {
          const pubRes = await springApi().post(endpoints["publish-template"](id));
          if (endpoints["template-notify-published"]) {
            await authApis()
              .post(endpoints["template-notify-published"](id))
              .catch(() => {});
          }
          message.success(
            getApiSuccessMessage(pubRes, "Đã ban hành đề cương mẫu thành công!"),
          );
          loadTemplates(page, searchText);
        } catch (err) {
          console.log(err);
          message.error(getApiErrorMessage(err, "Lỗi khi ban hành!"));
        }
      },
    });
  };

  return (
    <div className="w-full flex flex-col lg:flex-row items-start gap-6">
      <div className="flex-1 min-w-0 w-full bg-white border border-[#e2e8f0] rounded-[12px] p-6">
        <div className="flex flex-wrap justify-between items-center gap-3 mb-4">
          <div className="flex items-center gap-3">
            <Button
              type="text"
              icon={<ArrowLeftOutlined className="text-lg" />}
              onClick={() => nav("/specialist")}
              className="text-gray-500 hover:text-[#1890ff] hover:bg-[#eff6ff]"
            />
            <h2 className="text-[20px] font-bold text-[#1f2937] m-0">
              Quản lý Biểu mẫu Đề cương
            </h2>
          </div>

          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={resetFormToCreate}
            className="h-9 px-4 rounded-lg font-medium"
          >
            Tạo Template mới
          </Button>
        </div>

        <div className="mb-4 max-w-md">
          <CleanInput
            placeholder="Tìm kiếm mẫu đề cương theo tên hoặc phiên bản..."
            prefix={<SearchOutlined className="text-[#9ca3af]" />}
            allowClear
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
          />
        </div>

        <Spin spinning={loading}>
          {templates.length === 0 ? (
            <div className="py-12">
              <Empty description="Chưa có biểu mẫu đề cương nào" />
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {templates.map((record) => {
                const isPublished = Boolean(
                  record?.status === "Published" ||
                  record?.is_active ||
                  record?.layout_published_at,
                );
                return (
                  <div
                    key={record.id}
                    className="bg-[#f8fafc] hover:bg-white border border-[#e2e8f0] hover:border-[#93c5fd] rounded-[10px] px-4 py-3.5 flex flex-wrap items-center justify-between gap-3 transition-colors"
                  >
                    <div className="flex flex-wrap items-center gap-2.5 min-w-0">
                      <span className="font-bold text-[#1f2937] text-[14px]">
                        {record.name}
                      </span>
                      <span className="text-[13px] font-semibold text-[#1890ff]">
                        {record.version}
                      </span>
                      {isPublished ? (
                        <StatusTag status="published" />
                      ) : (
                        <StatusTag status="draft" />
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <Button
                        size="small"
                        onClick={() =>
                          nav(`/specialist/templates/${record.id}/builder`)
                        }
                        className="h-8 px-3 rounded-[8px] font-medium bg-[#eff6ff] text-[#1890ff] border-[#93c5fd] hover:bg-[#1890ff] hover:text-white"
                      >
                        Thiết kế Studio
                      </Button>

                      <Tooltip title="Nhân bản">
                        <Button
                          size="small"
                          icon={<CopyOutlined />}
                          onClick={() => handleClone(record.id)}
                          className="h-8 px-3 rounded-[8px] font-medium text-[#374151] border-[#e2e8f0]"
                        >
                          Nhân bản
                        </Button>
                      </Tooltip>

                      <Tooltip
                        title={
                          isPublished
                            ? "Mẫu đề cương này đã được ban hành"
                            : "Ban hành"
                        }
                      >
                        <Button
                          size="small"
                          type="text"
                          icon={<CheckCircleOutlined />}
                          disabled={isPublished}
                          className={
                            isPublished
                              ? "text-gray-300 cursor-not-allowed"
                              : "text-[#16a34a] hover:bg-[#f0fdf4] font-medium"
                          }
                          onClick={() => {
                            if (isPublished) return;
                            handlePublish(record.id, record);
                          }}
                        >
                          Ban hành
                        </Button>
                      </Tooltip>

                      <Tooltip title="Sửa thông tin">
                        <Button
                          size="small"
                          type="text"
                          icon={<EditOutlined />}
                          className="text-[#1890ff] hover:bg-[#eff6ff]"
                          onClick={() => handleStartEdit(record)}
                        />
                      </Tooltip>

                      <Tooltip
                        title={
                          Number(record.id) === 1
                            ? "Đề cương mẫu gốc dùng để kế thừa, không thể xóa"
                            : "Xóa"
                        }
                      >
                        <Button
                          size="small"
                          type="text"
                          danger={Number(record.id) !== 1}
                          disabled={Number(record.id) === 1}
                          icon={<DeleteOutlined />}
                          className={
                            Number(record.id) === 1
                              ? "text-[#9ca3af] cursor-not-allowed"
                              : "hover:bg-red-50"
                          }
                          onClick={() => {
                            if (Number(record.id) === 1) return;
                            handleDelete(record.id, record);
                          }}
                        />
                      </Tooltip>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Spin>

        {total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 mt-4 pt-3 border-t border-[#e2e8f0]">
            <span className="text-[13px] text-[#6b7280]">
              Tổng cộng {total} mẫu đề cương
            </span>
            <Pagination
              current={page}
              pageSize={10}
              total={total}
              showSizeChanger={false}
              onChange={(p) => loadTemplates(p, searchText)}
            />
          </div>
        )}
      </div>

      <div className="w-full lg:w-[400px] shrink-0 bg-white border-2 border-[#1890ff] rounded-[12px] p-6">
        <h3 className="text-[17px] font-bold text-[#1f2937] mt-0 mb-4">
          {editingTemplate
            ? "Cập nhật Biểu mẫu Đề cương"
            : "Tạo Biểu mẫu mới từ Nguồn chuẩn"}
        </h3>

        <Form
          form={form}
          layout="vertical"
          onFinish={handleSave}
          initialValues={{version: "v1.0"}}
        >
          <Form.Item name="id" hidden>
            <Input />
          </Form.Item>

          {!editingTemplate && (
            <Form.Item
              name="source_template_id"
              label={
                <span className="text-[13px] font-semibold text-[#374151]">
                  Nguồn tạo (Base Template)
                </span>
              }
              rules={[
                {required: true, message: "Vui lòng chọn mẫu để nhân bản!"},
              ]}
            >
              <LazySelect
                endpoint={endpoints["templates"]}
                placeholder="-- Chọn Mẫu Chuẩn --"
                labelField={(tpl) =>
                  tpl.id === 1
                    ? `[Hệ thống] ${tpl.name} - ${tpl.version}`
                    : `${tpl.name} - ${tpl.version}`
                }
              />
            </Form.Item>
          )}

          <Form.Item
            name="name"
            label={
              <span className="text-[13px] font-semibold text-[#374151]">
                Tên Template
              </span>
            }
            rules={[{required: true, message: "Vui lòng nhập tên Template"}]}
          >
            <CleanInput placeholder="VD: Mẫu Đề cương Khoa Ngoại ngữ" />
          </Form.Item>

          <Form.Item
            name="version"
            label={
              <span className="text-[13px] font-semibold text-[#374151]">
                Phiên bản (Version)
              </span>
            }
            rules={[
              {required: true, message: "Vui lòng nhập version"},
              {
                pattern: /^v\d+(\.\d+)?$/,
                message:
                  "Phiên bản phải có định dạng vX hoặc vX.Y (VD: v1.0, v2.1)",
              },
            ]}
          >
            <CleanInput placeholder="VD: v1.0" />
          </Form.Item>

          <div className="flex justify-end gap-2 mt-4">
            <Button
              onClick={resetFormToCreate}
              className="h-9 px-4 rounded-lg font-medium"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              htmlType="submit"
              className="h-9 px-4 rounded-lg font-medium"
            >
              {editingTemplate ? "Lưu thay đổi" : "Tạo từ Mẫu chuẩn"}
            </Button>
          </div>
        </Form>
      </div>
    </div>
  );
};

export default TemplateManagement;
