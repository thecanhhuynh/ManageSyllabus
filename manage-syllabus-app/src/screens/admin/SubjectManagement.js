import React, {useEffect, useState} from "react";
import {
  Table,
  Button,
  Modal,
  Form,
  Input,
  message,
  Space,
  InputNumber,
} from "antd";
import {
  EditOutlined,
  DeleteOutlined,
  PlusOutlined,
  ArrowLeftOutlined,
  SearchOutlined,
} from "@ant-design/icons";
import {authApis, endpoints} from "../../config/Apis";
import {useNavigate} from "react-router-dom";
import CleanInput from "../../components/common/CleanInput";
import {cleanFormData} from "../../utils/stringUtils";

/**
 * Trang quản lý danh mục môn học và cấu hình số tín chỉ (lý thuyết, thực hành, giờ tự học).
 */
const SubjectManagement = () => {
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [form] = Form.useForm();
  const nav = useNavigate();

  /**
   * Tải danh sách môn học có phân trang và hỗ trợ tìm kiếm theo mã hoặc tên.
   * @param {number} [currentPage=1] - Số trang cần tải.
   * @param {string} [query=""] - Từ khóa tìm kiếm.
   */
  const loadSubjects = async (currentPage = 1, query = "") => {
    setLoading(true);
    try {
      let url = `${endpoints["subjects"]}?page=${currentPage}`;
      if (query.trim()) {
        url += `&q=${encodeURIComponent(query.trim())}`;
      }
      const res = await authApis().get(url);
      setSubjects(res.data.results || res.data || []);
      setTotal(res.data.count || (res.data.results ? res.data.results.length : 0));
      setPage(currentPage);
    } catch (err) {
      message.error("Lỗi tải danh sách Môn học");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      loadSubjects(1, searchText);
    }, 400);
    return () => clearTimeout(timer);
  }, [searchText]);

  /**
   * Tự động tính lại số giờ tự học (30 giờ/TC lý thuyết + 15 giờ/TC thực hành) khi tín chỉ thay đổi.
   * @param {object} changedValues - Các trường vừa thay đổi trong biểu mẫu.
   * @param {object} allValues - Toàn bộ giá trị hiện tại của biểu mẫu.
   */
  const handleCreditChange = (changedValues, allValues) => {
    if (!changedValues.credit) return;
    if (
      changedValues.credit.number_theory === undefined &&
      changedValues.credit.number_practice === undefined
    ) {
      return;
    }
    const theory = Number(allValues?.credit?.number_theory || 0);
    const practice = Number(allValues?.credit?.number_practice || 0);
    form.setFieldsValue({
      credit: {
        hour_self_study: theory * 30 + practice * 15,
      },
    });
  };

  /**
   * Kiểm tra tổng số tín chỉ hợp lệ và tạo mới hoặc cập nhật thông tin môn học.
   * @param {object} rawValues - Dữ liệu thô từ biểu mẫu môn học.
   */
  const handleSave = async (rawValues) => {
    const values = cleanFormData(rawValues);
    const theory = Number(values?.credit?.number_theory || 0);
    const practice = Number(values?.credit?.number_practice || 0);
    if (theory + practice <= 0) {
      message.error("Tổng số tín chỉ lý thuyết và thực hành phải lớn hơn 0!");
      return;
    }

    try {
      if (values.id) {
        await authApis().patch(endpoints["update-subject"](values.id), values);
        message.success("Cập nhật thành công!");
      } else {
        await authApis().post(endpoints["subjects"], values);
        message.success("Thêm mới thành công!");
      }
      setIsModalVisible(false);
      loadSubjects();
    } catch (err) {
      const errMsg = err?.response?.data?.credit || err?.response?.data?.code || "Có lỗi xảy ra!";
      message.error(typeof errMsg === "string" ? errMsg : "Có lỗi xảy ra!");
    }
  };

  const handleDelete = async (id) => {
    try {
      await authApis().delete(endpoints["update-subject"](id));
      message.success("Xóa thành công!");
      loadSubjects();
    } catch (err) {
      message.error("Lỗi xóa dữ liệu!");
    }
  };

  const columns = [
    {title: "Mã môn", dataIndex: "code", key: "code", width: 140},
    {title: "Tên môn học", dataIndex: "name", key: "name", width: 320},
    {
      title: "Hành động",
      key: "action",
      width: 180,
      fixed: "right",
      render: (_, record) => (
        <Space size="small">
          <Button
            type="text"
            size="small"
            icon={<EditOutlined />}
            className="text-[#1890ff] hover:text-blue-700 hover:bg-blue-50 font-medium"
            onClick={() => {
              form.setFieldsValue(record);
              setIsModalVisible(true);
            }}
          >
            Sửa
          </Button>
          <Button
            type="text"
            size="small"
            disabled
            danger
            icon={<DeleteOutlined />}
            className="font-medium"
            onClick={() => handleDelete(record.id)}
          >
            Xóa
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs">
      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-3">
          <Button
            type="text"
            icon={<ArrowLeftOutlined className="text-lg" />}
            onClick={() => nav("/admin")}
            className="text-gray-500 hover:text-blue-600 hover:bg-blue-50"
          />
          <h2 className="text-xl font-bold text-gray-700 m-0">
            Quản lý Môn học
          </h2>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            form.resetFields();
            setIsModalVisible(true);
          }}
          className="h-9 px-4 rounded-lg"
        >
          Thêm môn học
        </Button>
      </div>

      <div className="mb-4 max-w-md">
        <CleanInput
          placeholder="Tìm kiếm môn học theo mã hoặc tên..."
          prefix={<SearchOutlined className="text-gray-400" />}
          allowClear
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
        />
      </div>

      <Table
        dataSource={subjects}
        columns={columns}
        rowKey="id"
        loading={loading}
        scroll={{x: 600}}
        pagination={{
          current: page,
          pageSize: 10,
          total: total,
          showTotal: (t) => `Tổng cộng ${t} môn học`,
          showSizeChanger: false,
          onChange: (p) => loadSubjects(p, searchText),
        }}
      />

      <Modal
        title={form.getFieldValue("id") ? "Sửa môn học" : "Thêm môn học"}
        open={isModalVisible}
        onCancel={() => setIsModalVisible(false)}
        onOk={() => form.submit()}
        width={600}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSave}
          onValuesChange={handleCreditChange}
        >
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
                {required: true, message: "Vui lòng nhập mã môn học"},
                {
                  pattern: /^[A-Z0-9_-]{2,20}$/,
                  message: "Mã môn chỉ gồm chữ in hoa, số, dấu gạch nối hoặc gạch dưới (2-20 ký tự)",
                },
              ]}
            >
              <CleanInput placeholder="VD: CS101, MATH_01" />
            </Form.Item>

            <Form.Item
              name="name"
              label="Tên môn học"
              rules={[{required: true, message: "Vui lòng nhập tên môn học"}]}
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
                rules={[{required: true, message: "Nhập số TC"}]}
              >
                <InputNumber className="w-full" min={0} placeholder="VD: 3" />
              </Form.Item>

              <Form.Item
                name={["credit", "number_practice"]}
                label="Thực hành"
                dependencies={[["credit", "number_theory"]]}
                rules={[
                  {required: true, message: "Nhập số TC"},
                  ({getFieldValue}) => ({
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
                rules={[{required: true, message: "Nhập số giờ"}]}
              >
                <InputNumber className="w-full" min={0} placeholder="VD: 90" />
              </Form.Item>
            </div>
          </div>
        </Form>
      </Modal>
    </div>
  );
};

export default SubjectManagement;
