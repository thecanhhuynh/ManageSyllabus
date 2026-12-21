import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Button,
  Modal,
  Form,
  Input,
  Tag,
  message,
  Popconfirm,
  Spin,
  Empty,
} from "antd";
import {
  PlusOutlined,
  ArrowLeftOutlined,
  SearchOutlined,
} from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../../config/contexts/MyContext";
import { useSyllabusStore } from "../../store/useSyllabusStore";
import CleanInput from "../../components/common/CleanInput";
import { cleanWhitespace } from "../../utils/stringUtils";
import { getApiErrorMessage, getApiSuccessMessage } from "../../utils/apiMessage";

/**
 * Trang quản lý nhóm danh mục lựa chọn (Attribute Group) và các giá trị tùy chọn con
 * theo bố cục Master-Detail 2 cột (Figma Screen 19B).
 */
const AttributeGroupManagement = () => {
  const { isSpecialist, homeRoute } = useAuth();
  const location = useLocation();
  const nav = useNavigate();
  const [form] = Form.useForm();

  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [selectedGroupId, setSelectedGroupId] = useState(null);

  const [groupModal, setGroupModal] = useState({ open: false, record: null });
  const [savingGroup, setSavingGroup] = useState(false);
  const [draftValueInput, setDraftValueInput] = useState("");
  const [draftValues, setDraftValues] = useState([]);
  const [draftValuesError, setDraftValuesError] = useState("");

  const [newValueName, setNewValueName] = useState("");
  const [addingValue, setAddingValue] = useState(false);
  const [editingValueId, setEditingValueId] = useState(null);
  const [editValueName, setEditValueName] = useState("");

  const isSpecialistView =
    location.pathname.startsWith("/specialist") || isSpecialist;
  const backRoute = isSpecialistView ? "/specialist" : homeRoute;

  const loadGroups = useCallback(async (preferredId = null) => {
    setLoading(true);
    try {
      const res = await authApis().get(endpoints["attribute-groups"]);
      const list = res.data?.results || res.data || [];
      setGroups(list);
      setSelectedGroupId((prevId) => {
        if (preferredId && list.some((g) => g.id === preferredId)) {
          return preferredId;
        }
        if (prevId && list.some((g) => g.id === prevId)) {
          return prevId;
        }
        return list[0]?.id ?? null;
      });
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi tải danh sách nhóm danh mục!"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadGroups();
  }, [loadGroups]);

  const filteredGroups = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    if (!q) return groups;
    return groups.filter((g) => {
      const nameMatch = (g.name || "").toLowerCase().includes(q);
      const valMatch = (g.attribute_values || []).some((v) =>
        (v.name_value || "").toLowerCase().includes(q),
      );
      return nameMatch || valMatch;
    });
  }, [groups, searchText]);

  const selectedGroup = useMemo(
    () =>
      groups.find((g) => g.id === selectedGroupId) ||
      filteredGroups[0] ||
      null,
    [groups, filteredGroups, selectedGroupId],
  );

  const totalValuesCount = useMemo(
    () =>
      groups.reduce(
        (sum, g) => sum + (Array.isArray(g.attribute_values) ? g.attribute_values.length : 0),
        0,
      ),
    [groups],
  );

  const handleSelectGroup = (groupId) => {
    setSelectedGroupId(groupId);
    setNewValueName("");
    setEditingValueId(null);
    setEditValueName("");
  };

  const handleOpenGroupModal = (record = null) => {
    setGroupModal({ open: true, record });
    setDraftValueInput("");
    setDraftValues([]);
    setDraftValuesError("");
    if (record) {
      form.setFieldsValue({ name: record.name });
      return;
    }
    form.resetFields();
  };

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

  const handleSaveGroup = async () => {
    try {
      const values = await form.validateFields();
      const name = cleanWhitespace(values.name);

      if (groupModal.record) {
        setSavingGroup(true);
        await authApis().patch(
          endpoints["attribute-group-detail"](groupModal.record.id),
          { name },
        );
        message.success("Cập nhật tên nhóm danh mục thành công!");
        useSyllabusStore.getState().invalidateSelectionDictionary();
        setGroupModal({ open: false, record: null });
        await loadGroups(groupModal.record.id);
        return;
      }

      if (draftValues.length === 0) {
        setDraftValuesError("Vui lòng thêm ít nhất 1 giá trị cho nhóm danh mục!");
        return;
      }

      setSavingGroup(true);
      const res = await authApis().post(endpoints["attribute-groups"], {
        name,
        values: draftValues,
      });
      message.success("Tạo nhóm danh mục mới thành công!");
      useSyllabusStore.getState().invalidateSelectionDictionary();
      setGroupModal({ open: false, record: null });
      await loadGroups(res?.data?.id || null);
    } catch (err) {
      if (err?.errorFields) return;
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi lưu nhóm danh mục!"));
    } finally {
      setSavingGroup(false);
    }
  };

  const handleDeleteGroup = async (id) => {
    try {
      await authApis().delete(endpoints["attribute-group-detail"](id));
      message.success("Đã xóa nhóm danh mục!");
      useSyllabusStore.getState().invalidateSelectionDictionary();
      await loadGroups();
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi xóa nhóm danh mục!"));
    }
  };

  const handleAddValue = async () => {
    const valText = cleanWhitespace(newValueName);
    if (!valText) {
      message.warning("Vui lòng nhập tên giá trị!");
      return;
    }
    if (!selectedGroup?.id) return;

    setAddingValue(true);
    try {
      const res = await authApis().post(
        endpoints["attribute-group-values"](selectedGroup.id),
        { name_value: valText },
      );
      message.success(`Đã thêm giá trị "${valText}"!`);
      useSyllabusStore.getState().invalidateSelectionDictionary();
      setNewValueName("");
      setGroups((prev) =>
        prev.map((g) =>
          g.id === selectedGroup.id
            ? { ...g, attribute_values: [...(g.attribute_values || []), res.data] }
            : g,
        ),
      );
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi thêm giá trị!"));
    } finally {
      setAddingValue(false);
    }
  };

  const handleUpdateValue = async (valId) => {
    const newName = cleanWhitespace(editValueName);
    if (!newName) {
      message.warning("Tên giá trị không được để trống!");
      return;
    }
    if (!selectedGroup?.id) return;

    try {
      const res = await authApis().patch(
        endpoints["attribute-group-value-detail"](selectedGroup.id, valId),
        { name_value: newName },
      );
      message.success("Đã cập nhật tên giá trị!");
      useSyllabusStore.getState().invalidateSelectionDictionary();
      setEditingValueId(null);
      setEditValueName("");
      setGroups((prev) =>
        prev.map((g) =>
          g.id === selectedGroup.id
            ? {
                ...g,
                attribute_values: (g.attribute_values || []).map((v) =>
                  v.id === valId ? res.data : v,
                ),
              }
            : g,
        ),
      );
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi cập nhật giá trị!"));
    }
  };

  const handleDeleteValue = async (valId) => {
    if (!selectedGroup?.id) return;
    try {
      const res = await authApis().delete(
        endpoints["attribute-group-value-detail"](selectedGroup.id, valId),
      );
      message.success(getApiSuccessMessage(res, "Đã xóa giá trị!"));
      useSyllabusStore.getState().invalidateSelectionDictionary();
      setGroups((prev) =>
        prev.map((g) =>
          g.id === selectedGroup.id
            ? {
                ...g,
                attribute_values: (g.attribute_values || []).filter(
                  (v) => v.id !== valId,
                ),
              }
            : g,
        ),
      );
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi xóa giá trị!"));
    }
  };

  const selectedValues = selectedGroup?.attribute_values || [];

  return (
    <div className="w-full pb-8">
      {/* Page Header matching Figma 19B */}
      <div className="flex flex-wrap items-start justify-between gap-4 mb-[20px]">
        <div className="flex items-start gap-2.5">
          {isSpecialistView && (
            <Button
              type="text"
              icon={<ArrowLeftOutlined />}
              onClick={() => nav(backRoute)}
              className="mt-0.5 text-[#6b7280] hover:text-[#1890ff] hover:bg-[#eff6ff]"
            />
          )}
          <div>
            <h1 className="text-[22px] font-bold text-[#1f2937] m-0 leading-tight">
              Quản lý Danh mục Lựa chọn
            </h1>
            <p className="text-[13px] text-[#6b7280] mt-1 mb-0">
              Cấu hình các nhóm danh mục dropdown và giá trị tùy chọn dùng trong biểu mẫu đề cương
            </p>
          </div>
        </div>

        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => handleOpenGroupModal(null)}
          className="h-9 px-4 rounded-[8px] font-semibold"
        >
          Tạo nhóm mới
        </Button>
      </div>

      {/* Master-Detail 2-Column Split */}
      <Spin spinning={loading}>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-[20px] items-start">
          {/* LEFT PANEL: Danh sách nhóm */}
          <div className="lg:col-span-5 bg-white border border-[#e2e8f0] rounded-[12px] p-4 flex flex-col gap-3">
            <CleanInput
              placeholder="Tìm kiếm nhóm danh mục..."
              prefix={<SearchOutlined className="text-[#9ca3af]" />}
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              allowClear
              className="h-9 rounded-[8px]"
            />

            <div className="flex items-center justify-between text-[12px] px-0.5">
              <span className="text-[11px] font-bold uppercase tracking-wide text-[#9ca3af]">
                {`Danh sách nhóm (${filteredGroups.length})`}
              </span>
              <span className="font-medium text-[#6b7280]">
                {`Tổng ${totalValuesCount} giá trị`}
              </span>
            </div>

            {filteredGroups.length === 0 ? (
              <div className="py-10">
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Không tìm thấy nhóm danh mục nào"
                />
              </div>
            ) : (
              <div className="flex flex-col gap-2.5 max-h-[580px] overflow-y-auto custom-thin-scrollbar pr-0.5">
                {filteredGroups.map((group) => {
                  const vals = group.attribute_values || [];
                  const isActive = selectedGroup?.id === group.id;
                  const previewText =
                    vals.length > 0
                      ? vals.map((v) => v.name_value).join(", ")
                      : "Chưa có giá trị tùy chọn nào";

                  return (
                    <div
                      key={group.id}
                      role="button"
                      tabIndex={0}
                      onClick={() => handleSelectGroup(group.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          handleSelectGroup(group.id);
                        }
                      }}
                      className={`px-3.5 py-3 rounded-[10px] border transition-colors cursor-pointer select-none ${
                        isActive
                          ? "bg-[#eff6ff] border-[#1890ff]"
                          : "bg-white border-[#e2e8f0] hover:border-[#1890ff]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={`text-[14px] truncate ${
                            isActive
                              ? "font-bold text-[#1890ff]"
                              : "font-semibold text-[#1f2937]"
                          }`}
                        >
                          {group.name}
                        </span>
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${
                            isActive
                              ? "bg-[#1890ff] text-white"
                              : "bg-[#f0fdf4] text-[#16a34a]"
                          }`}
                        >
                          {`${vals.length} mục`}
                        </span>
                      </div>
                      <div className="text-[12px] text-[#6b7280] mt-1 truncate">
                        {previewText}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* RIGHT PANEL: Chi tiết & Quản lý giá trị inline */}
          <div className="lg:col-span-7 bg-white border-[1.5px] border-[#1890ff] rounded-[12px] p-[20px] flex flex-col gap-4">
            {!selectedGroup ? (
              <div className="py-16">
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Chọn một nhóm danh mục ở cột bên trái để quản lý các giá trị tùy chọn"
                />
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h2 className="text-[18px] font-bold text-[#1f2937] m-0">
                        {selectedGroup.name}
                      </h2>
                    </div>
                    <p className="text-[12px] text-[#6b7280] mt-1 mb-0">
                      Các giá trị này sẽ xuất hiện trong ô Dropdown khi giảng viên soạn đề cương
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      onClick={() => handleOpenGroupModal(selectedGroup)}
                      className="h-9 px-3.5 rounded-[8px] font-medium"
                    >
                      Đổi tên
                    </Button>
                    <Popconfirm
                      title="Xóa nhóm danh mục này?"
                      description="Các tiểu mục đề cương đang dùng nhóm này có thể bị ảnh hưởng."
                      onConfirm={() => handleDeleteGroup(selectedGroup.id)}
                      okText="Xóa"
                      cancelText="Hủy"
                      okButtonProps={{ danger: true }}
                    >
                      <Button danger className="h-9 px-3.5 rounded-[8px] font-medium">
                        Xóa nhóm
                      </Button>
                    </Popconfirm>
                  </div>
                </div>

                {/* Quick-Add Value Bar */}
                <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] p-2.5 flex items-center gap-2.5">
                  <CleanInput
                    placeholder="Nhập giá trị mới (VD: Kiến thức thực tập tốt nghiệp)..."
                    value={newValueName}
                    onChange={(e) => setNewValueName(e.target.value)}
                    onPressEnter={handleAddValue}
                    className="flex-1 h-9 rounded-[8px] bg-white"
                  />
                  <Button
                    type="primary"
                    icon={<PlusOutlined />}
                    loading={addingValue}
                    onClick={handleAddValue}
                    className="h-9 px-4 rounded-[8px] font-semibold shrink-0"
                  >
                    Thêm giá trị
                  </Button>
                </div>

                {/* Numbered Values List */}
                {selectedValues.length === 0 ? (
                  <div className="py-10 bg-[#f8fafc] rounded-[10px] border border-dashed border-[#cbd5e1]">
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description="Nhóm này chưa có giá trị nào. Hãy nhập ở ô phía trên để thêm mới."
                    />
                  </div>
                ) : (
                  <div className="flex flex-col gap-2 max-h-[440px] overflow-y-auto custom-thin-scrollbar pr-0.5">
                    {selectedValues.map((item, idx) => {
                      const isEditing = editingValueId === item.id;
                      return (
                        <div
                          key={item.id}
                          className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[8px] px-3.5 py-2.5 flex items-center justify-between gap-3"
                        >
                          <div className="flex items-center gap-3 flex-1 min-w-0">
                            <span className="px-2 py-0.5 rounded-[6px] bg-white border border-[#e2e8f0] text-[11px] font-semibold text-[#6b7280] tabular-nums shrink-0">
                              {String(idx + 1).padStart(2, "0")}
                            </span>
                            {isEditing ? (
                              <CleanInput
                                size="small"
                                value={editValueName}
                                onChange={(e) => setEditValueName(e.target.value)}
                                onPressEnter={() => handleUpdateValue(item.id)}
                                className="flex-1 max-w-[380px] h-8 rounded-[6px]"
                                autoFocus
                              />
                            ) : (
                              <span className="text-[14px] font-medium text-[#1f2937] truncate">
                                {item.name_value}
                              </span>
                            )}
                          </div>

                          <div className="flex items-center gap-2 shrink-0 text-[12px]">
                            {isEditing ? (
                              <>
                                <button
                                  type="button"
                                  onClick={() => handleUpdateValue(item.id)}
                                  className="bg-transparent border-0 p-1 text-[#16a34a] font-semibold cursor-pointer hover:underline"
                                >
                                  Lưu
                                </button>
                                <span className="text-[#cbd5e1]">·</span>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingValueId(null);
                                    setEditValueName("");
                                  }}
                                  className="bg-transparent border-0 p-1 text-[#6b7280] font-medium cursor-pointer hover:text-[#1f2937]"
                                >
                                  Hủy
                                </button>
                              </>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingValueId(item.id);
                                    setEditValueName(item.name_value);
                                  }}
                                  className="bg-transparent border-0 p-1 text-[#1890ff] font-semibold cursor-pointer hover:text-[#096dd9]"
                                >
                                  Sửa
                                </button>
                                <span className="text-[#cbd5e1]">·</span>
                                <Popconfirm
                                  title="Xóa giá trị này?"
                                  onConfirm={() => handleDeleteValue(item.id)}
                                  okText="Xóa"
                                  cancelText="Hủy"
                                  okButtonProps={{ danger: true }}
                                >
                                  <button
                                    type="button"
                                    className="bg-transparent border-0 p-1 text-[#ef4444] font-medium cursor-pointer hover:text-[#dc2626]"
                                  >
                                    Xóa
                                  </button>
                                </Popconfirm>
                              </>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                <div className="text-[12px] text-[#9ca3af] pt-1">
                  Mọi thay đổi được đồng bộ trực tiếp tới các mục Selection trong Template Builder và Đề cương.
                </div>
              </>
            )}
          </div>
        </div>
      </Spin>

      {/* Modal Tạo mới / Đổi tên nhóm */}
      <Modal
        title={
          <span className="text-[18px] font-bold text-[#1f2937]">
            {groupModal.record ? "Đổi tên nhóm danh mục" : "Tạo nhóm danh mục mới"}
          </span>
        }
        open={groupModal.open}
        onCancel={() => setGroupModal({ open: false, record: null })}
        destroyOnHidden
        footer={
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              onClick={() => setGroupModal({ open: false, record: null })}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              loading={savingGroup}
              onClick={handleSaveGroup}
              className="h-9 px-4 rounded-[8px] font-semibold"
            >
              {groupModal.record ? "Lưu thay đổi" : "Tạo nhóm"}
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

          {!groupModal.record && (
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
                  placeholder="Nhập giá trị (VD: Trực tiếp (Face-to-face))..."
                  className="h-10 rounded-[8px] flex-1"
                />
                <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={handleAddDraftValue}
                  className="h-10 px-4 rounded-[8px] font-medium shrink-0"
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
                    Chưa có giá trị nào. Nhập giá trị ở ô trên và bấm «Thêm» hoặc nhấn Enter.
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
    </div>
  );
};

export default AttributeGroupManagement;
