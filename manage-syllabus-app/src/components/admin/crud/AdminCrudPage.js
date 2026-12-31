import React, { useMemo } from "react";
import { Table, Button, Modal, Form, Space } from "antd";
import {
  EditOutlined,
  DeleteOutlined,
  PlusOutlined,
  ArrowLeftOutlined,
  SearchOutlined,
} from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import CleanInput from "../../common/CleanInput";

const AdminCrudPage = ({
  title,
  addButtonLabel,
  searchPlaceholder,
  totalLabel,
  modalCreateTitle,
  modalEditTitle,
  modalWidth,
  backPath = "/admin",
  crud,
  columns,
  showIndexColumn = true,
  actionColumnWidth = 180,
  disableDelete = false,
  tableScrollX = 740,
  extraFilters = null,
  renderExtraActions = null,
  onFormValuesChange,
  renderFormFields,
}) => {
  const nav = useNavigate();

  const resolvedColumns = useMemo(() => {
    const result = [];
    if (showIndexColumn) {
      result.push({
        title: "STT",
        key: "stt",
        width: 80,
        render: (_, __, index) => (
          <span className="text-[#6b7280] font-medium">
            {(crud.page - 1) * 10 + index + 1}
          </span>
        ),
      });
    }
    result.push(...columns);
    result.push({
      title: "Hành động",
      key: "action",
      width: actionColumnWidth,
      fixed: "right",
      render: (_, record) => (
        <Space size="small">
          {renderExtraActions && renderExtraActions(record)}
          <Button
            type="text"
            size="small"
            icon={<EditOutlined />}
            className="text-[#1890ff] hover:text-blue-700 hover:bg-blue-50 font-medium"
            onClick={() => crud.openEditModal(record)}
          >
            Sửa
          </Button>
          <Button
            type="text"
            size="small"
            danger
            disabled={disableDelete}
            icon={<DeleteOutlined />}
            className={disableDelete ? "font-medium" : "hover:bg-red-50 font-medium"}
            onClick={() => crud.handleDelete(record.id)}
          >
            Xóa
          </Button>
        </Space>
      ),
    });
    return result;
  }, [
    showIndexColumn,
    columns,
    actionColumnWidth,
    disableDelete,
    renderExtraActions,
    crud,
  ]);

  return (
    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs">
      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-3">
          <Button
            type="text"
            icon={<ArrowLeftOutlined className="text-lg" />}
            onClick={() => nav(backPath)}
            className="text-gray-500 hover:text-blue-600 hover:bg-blue-50"
          />
          <h2 className="text-xl font-bold text-gray-700 m-0">{title}</h2>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={crud.openCreateModal}
          className="h-9 px-4 rounded-lg"
        >
          {addButtonLabel}
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-4 mb-4">
        <div className="max-w-md flex-1">
          <CleanInput
            placeholder={searchPlaceholder}
            prefix={<SearchOutlined className="text-gray-400" />}
            allowClear
            value={crud.searchText}
            onChange={(e) => crud.setSearchText(e.target.value)}
          />
        </div>
        {extraFilters}
      </div>

      <Table
        dataSource={crud.items}
        columns={resolvedColumns}
        rowKey="id"
        loading={crud.loading}
        scroll={{ x: tableScrollX }}
        pagination={{
          current: crud.page,
          pageSize: 10,
          total: crud.total,
          showTotal: (t) => `Tổng cộng ${t} ${totalLabel}`,
          showSizeChanger: false,
          onChange: crud.handlePageChange,
        }}
      />

      <Modal
        title={crud.editingId ? modalEditTitle : modalCreateTitle}
        open={crud.isModalOpen}
        onCancel={crud.closeModal}
        onOk={() => crud.form.submit()}
        width={modalWidth}
      >
        <Form
          form={crud.form}
          layout="vertical"
          onFinish={crud.handleSave}
          onValuesChange={onFormValuesChange}
        >
          {renderFormFields(crud.form, crud.editingId)}
        </Form>
      </Modal>
    </div>
  );
};

export default AdminCrudPage;
