import React, {useEffect, useState} from "react";
import {Table, Button, Modal, Form, Input, message, Space} from "antd";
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
import {getApiErrorMessage} from "../../utils/apiMessage";

/**
 * Trang quản lý danh mục các Khoa trong trường, hỗ trợ tìm kiếm, thêm và chỉnh sửa.
 */
const FacultyManagement = () => {
  const [faculties, setFaculties] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [form] = Form.useForm();
  const nav = useNavigate();

  /**
   * Tải danh sách Khoa có phân trang và hỗ trợ tìm kiếm theo tên.
   * @param {number} [currentPage=1] - Số trang cần tải.
   * @param {string} [query=""] - Từ khóa tìm kiếm.
   */
  const loadFaculties = async (currentPage = 1, query = "") => {
    setLoading(true);
    try {
      let url = `${endpoints["faculties"]}?page=${currentPage}`;
      if (query.trim()) {
        url += `&q=${encodeURIComponent(query.trim())}`;
      }
      const res = await authApis().get(url);
      setFaculties(res.data.results || res.data || []);
      setTotal(res.data.count || (res.data.results ? res.data.results.length : 0));
      setPage(currentPage);
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi tải danh sách Khoa"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      loadFaculties(1, searchText);
    }, 400);
    return () => clearTimeout(timer);
  }, [searchText]);

  /**
   * Chuẩn hóa dữ liệu và gửi yêu cầu tạo mới hoặc cập nhật thông tin Khoa.
   * @param {object} rawValues - Dữ liệu thô từ biểu mẫu Khoa.
   */
  const handleSave = async (rawValues) => {
    const values = cleanFormData(rawValues);
    try {
      if (values.id) {
        await authApis().patch(endpoints["update-faculty"](values.id), values);
        message.success("Cập nhật thành công!");
      } else {
        await authApis().post(endpoints["faculties"], values);
        message.success("Thêm mới thành công!");
      }
      setIsModalVisible(false);
      loadFaculties(page, searchText);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleDelete = async (id) => {
    try {
      await authApis().delete(endpoints["update-faculty"](id));
      message.success("Xóa thành công!");
      loadFaculties();
    } catch (err) {
      message.error(getApiErrorMessage(err, "Lỗi xóa dữ liệu!"));
    }
  };

  const columns = [
    {
      title: "STT",
      key: "stt",
      width: 80,
      render: (_, __, index) => (
        <span className="text-[#6b7280] font-medium">
          {(page - 1) * 10 + index + 1}
        </span>
      ),
    },
    {
      title: "Tên Khoa",
      dataIndex: "name",
      key: "name",
      render: (name) => (
        <span>{name}</span>
      ),
    },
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
            Quản lý Khoa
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
          Thêm Khoa
        </Button>
      </div>

      <div className="mb-4 max-w-md">
        <CleanInput
          placeholder="Tìm kiếm khoa theo tên..."
          prefix={<SearchOutlined className="text-gray-400" />}
          allowClear
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
        />
      </div>

      <Table
        dataSource={faculties}
        columns={columns}
        rowKey="id"
        loading={loading}
        scroll={{x: 550}}
        pagination={{
          current: page,
          pageSize: 10,
          total: total,
          showTotal: (t) => `Tổng cộng ${t} khoa`,
          showSizeChanger: false,
          onChange: (p) => loadFaculties(p, searchText),
        }}
      />

      <Modal
        title={form.getFieldValue("id") ? "Sửa Khoa" : "Thêm Khoa"}
        open={isModalVisible}
        onCancel={() => setIsModalVisible(false)}
        onOk={() => form.submit()}
      >
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="id" hidden>
            <Input />
          </Form.Item>
          <Form.Item
            name="name"
            label="Tên Khoa"
            rules={[{required: true, message: "Vui lòng nhập tên khoa"}]}
          >
            <CleanInput placeholder="Nhập tên khoa..." />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default FacultyManagement;
