import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Button,
  Modal,
  message,
  Popconfirm,
  Spin,
  Empty,
} from "antd";
import {
  PlusOutlined,
  ArrowLeftOutlined,
  SearchOutlined,
  ExclamationCircleFilled,
} from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../../config/contexts/MyContext";
import { useSyllabusStore } from "../../store/useSyllabusStore";
import CleanInput from "../../components/common/CleanInput";
import AttributeGroupFormModal from "../../components/common/AttributeGroupFormModal";
import OptionPillGroup from "../../components/common/OptionPillGroup";
import AcademicCatalogPanel from "../../components/admin/AcademicCatalogPanel";
import { cleanWhitespace } from "../../utils/stringUtils";
import { getApiErrorMessage, getApiSuccessMessage } from "../../utils/apiMessage";

const AttributeGroupManagement = () => {
  const { isSpecialist, homeRoute } = useAuth();
  const location = useLocation();
  const nav = useNavigate();

  const [activeCatalogTab, setActiveCatalogTab] = useState("selection_groups");
  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [selectedGroupId, setSelectedGroupId] = useState(null);

  const [groupModal, setGroupModal] = useState({ open: false, record: null });
  const [deleteModal, setDeleteModal] = useState({
    open: false,
    group: null,
    usage: null,
    loadingUsage: false,
    deleting: false,
  });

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
  };

  const handleGroupSaved = async (savedGroup) => {
    const preferredId = savedGroup?.id || groupModal.record?.id || null;
    setGroupModal({ open: false, record: null });
    await loadGroups(preferredId);
  };

  const handleOpenDeleteGroupModal = async (group) => {
    if (!group?.id) return;
    setDeleteModal({
      open: true,
      group,
      usage: null,
      loadingUsage: true,
      deleting: false,
    });
    try {
      const res = await authApis().get(endpoints["attribute-group-usage"](group.id));
      setDeleteModal((prev) => ({
        ...prev,
        usage: res.data || null,
        loadingUsage: false,
      }));
    } catch {
      setDeleteModal((prev) => ({ ...prev, loadingUsage: false }));
    }
  };

  const handleConfirmDeleteGroup = async () => {
    const groupId = deleteModal.group?.id;
    if (!groupId) return;
    setDeleteModal((prev) => ({ ...prev, deleting: true }));
    try {
      await authApis().delete(endpoints["attribute-group-detail"](groupId));
      message.success("Đã xóa nhóm danh mục và đồng bộ các đề cương liên quan!");
      useSyllabusStore.getState().invalidateSelectionDictionary();
      setDeleteModal({
        open: false,
        group: null,
        usage: null,
        loadingUsage: false,
        deleting: false,
      });
      await loadGroups();
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi xóa nhóm danh mục!"));
      setDeleteModal((prev) => ({ ...prev, deleting: false }));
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
              Quản lý Danh mục Hệ thống
            </h1>
            <p className="text-[13px] text-[#6b7280] mt-1 mb-0">
              Thiết lập các nhóm danh mục lựa chọn và danh mục học thuật dùng chung toàn hệ thống
            </p>
          </div>
        </div>

        {activeCatalogTab === "selection_groups" && (
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => handleOpenGroupModal(null)}
            className="font-semibold"
          >
            Tạo nhóm mới
          </Button>
        )}
      </div>

      <div className="mb-4">
        <OptionPillGroup
          size="md"
          value={activeCatalogTab}
          onChange={setActiveCatalogTab}
          options={[
            { value: "selection_groups", label: "Danh mục lựa chọn" },
            { value: "academic_catalogs", label: "Danh mục học thuật" },
          ]}
        />
      </div>

      {activeCatalogTab === "academic_catalogs" ? (
        <AcademicCatalogPanel />
      ) : (
      <Spin spinning={loading}>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-[20px] items-start">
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
                      Các giá trị này sẽ xuất hiện trong danh sách lựa chọn khi giảng viên soạn đề cương
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      onClick={() => handleOpenGroupModal(selectedGroup)}
                      className="h-9 px-3.5 rounded-[8px] font-medium"
                    >
                      Đổi tên
                    </Button>
                    <Button
                      danger
                      onClick={() => handleOpenDeleteGroupModal(selectedGroup)}
                    >
                      Xóa nhóm
                    </Button>
                  </div>
                </div>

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

                          <div className="flex items-center gap-1 shrink-0">
                            {isEditing ? (
                              <>
                                <Button
                                  type="text"
                                  size="small"
                                  onClick={() => handleUpdateValue(item.id)}
                                  className="text-[#16a34a] font-semibold"
                                >
                                  Lưu
                                </Button>
                                <Button
                                  type="text"
                                  size="small"
                                  onClick={() => {
                                    setEditingValueId(null);
                                    setEditValueName("");
                                  }}
                                  className="text-[#6b7280]"
                                >
                                  Hủy
                                </Button>
                              </>
                            ) : (
                              <>
                                <Button
                                  type="text"
                                  size="small"
                                  onClick={() => {
                                    setEditingValueId(item.id);
                                    setEditValueName(item.name_value);
                                  }}
                                  className="text-[#1890ff] font-semibold"
                                >
                                  Sửa
                                </Button>
                                <Popconfirm
                                  title="Xóa giá trị này?"
                                  onConfirm={() => handleDeleteValue(item.id)}
                                  okText="Xóa"
                                  cancelText="Hủy"
                                  okButtonProps={{ danger: true }}
                                >
                                  <Button type="text" size="small" danger>
                                    Xóa
                                  </Button>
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
                  Mọi thay đổi được đồng bộ trực tiếp tới các mục lựa chọn trong Thiết kế biểu mẫu và Đề cương môn học.
                </div>
              </>
            )}
          </div>
        </div>
      </Spin>
      )}

      <AttributeGroupFormModal
        open={groupModal.open}
        record={groupModal.record}
        onCancel={() => setGroupModal({ open: false, record: null })}
        onSuccess={handleGroupSaved}
      />

      <Modal
        open={deleteModal.open}
        title={
          <span className="inline-flex items-center gap-2 text-[#1f2937]">
            <ExclamationCircleFilled className="text-[#ef4444]" />
            <span>Xác nhận xóa nhóm danh mục</span>
          </span>
        }
        onCancel={() =>
          setDeleteModal({
            open: false,
            group: null,
            usage: null,
            loadingUsage: false,
            deleting: false,
          })
        }
        okText="Xóa nhóm & Đồng bộ"
        cancelText="Hủy"
        okButtonProps={{
          danger: true,
          loading: deleteModal.deleting,
          disabled: deleteModal.loadingUsage,
        }}
        onOk={handleConfirmDeleteGroup}
        destroyOnHidden
      >
        <Spin spinning={deleteModal.loadingUsage}>
          <div className="py-2 flex flex-col gap-3 text-[13px] text-[#374151]">
            <p className="m-0">
              Bạn có chắc chắn muốn xóa nhóm danh mục{" "}
              <strong className="text-[#1f2937]">{deleteModal.group?.name}</strong>?
            </p>
            {deleteModal.usage &&
            (deleteModal.usage.template_count > 0 || deleteModal.usage.syllabus_count > 0) ? (
              <div className="rounded-[8px] border border-[#fecaca] bg-[#fef2f2] p-3 text-[#991b1b] flex flex-col gap-1.5">
                <div className="font-semibold">
                  Cảnh báo ảnh hưởng đồng bộ:
                </div>
                <div>
                  Nhóm này đang được sử dụng trong{" "}
                  <strong>{deleteModal.usage.template_count} đề cương mẫu</strong> và{" "}
                  <strong>{deleteModal.usage.syllabus_count} đề cương môn học</strong>.
                </div>
                {Array.isArray(deleteModal.usage.template_names) &&
                  deleteModal.usage.template_names.length > 0 && (
                    <div className="text-[12px]">
                      Biểu mẫu ảnh hưởng:{" "}
                      <strong>{deleteModal.usage.template_names.join(", ")}</strong>
                    </div>
                  )}
                <div className="text-[12px]">
                  Khi xác nhận xóa, các mục lựa chọn sử dụng nhóm này sẽ bị{" "}
                  <strong>xóa đồng bộ khỏi cả đề cương mẫu lẫn đề cương thật</strong> và
                  không thể hoàn tác.
                </div>
              </div>
            ) : (
              !deleteModal.loadingUsage && (
                <div className="rounded-[8px] border border-[#e2e8f0] bg-[#f8fafc] p-3 text-[#4b5563] text-[12px]">
                  Nhóm danh mục này hiện chưa được sử dụng trong đề cương mẫu hoặc đề cương môn học nào.
                </div>
              )
            )}
          </div>
        </Spin>
      </Modal>
    </div>
  );
};

export default AttributeGroupManagement;
