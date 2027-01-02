import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Button, Empty, Popconfirm, Spin, Tag, Tooltip, message } from "antd";
import { PlusOutlined, SearchOutlined } from "@ant-design/icons";
import { authApis, endpoints } from "../../config/Apis";
import CleanInput from "../common/CleanInput";
import { cleanWhitespace } from "../../utils/stringUtils";
import { getApiErrorMessage } from "../../utils/apiMessage";

export const ACADEMIC_CATALOG_CONFIGS = [
  {
    key: "type_assessment",
    title: "Loại đánh giá",
    description:
      "Các thành phần đánh giá dùng chung cho bảng Đánh giá môn học (VD: Đánh giá quá trình, Giữa kỳ, Cuối kỳ).",
    placeholder: "VD: Đánh giá thực hành (Practice)...",
    listEndpoint: endpoints["type-assessments"],
    detailEndpoint: endpoints["type-assessment-detail"],
    usageUnit: "đề cương",
  },
  {
    key: "schedule_group",
    title: "Nhóm lớp học",
    description:
      "Các nhóm ca học/lớp dùng trong Kế hoạch giảng dạy (VD: Lớp buổi sáng, Lớp buổi chiều, Lớp chất lượng cao).",
    placeholder: "VD: Lớp buổi tối...",
    listEndpoint: endpoints["schedule-groups"],
    detailEndpoint: endpoints["schedule-group-detail"],
    usageUnit: "đề cương",
  },
  {
    key: "type_material",
    title: "Loại học liệu",
    description:
      "Phân loại học liệu dùng trong mục Học liệu (VD: Giáo trình, Tài liệu tham khảo, Phần mềm).",
    placeholder: "VD: Tài liệu trực tuyến...",
    listEndpoint: endpoints["type-materials"],
    detailEndpoint: endpoints["type-material-detail"],
    usageUnit: "đề cương",
  },
  {
    key: "type_requirement",
    title: "Loại môn điều kiện",
    description:
      "Phân loại điều kiện học phần (VD: Môn tiên quyết, Môn học trước, Môn song hành). Tối đa 30 ký tự.",
    placeholder: "VD: Môn tự chọn bổ trợ...",
    listEndpoint: endpoints["type-requirements"],
    detailEndpoint: endpoints["type-requirement-detail"],
    usageUnit: "môn học",
    maxLength: 30,
  },
];

const AcademicCatalogPanel = () => {
  const [selectedKey, setSelectedKey] = useState(ACADEMIC_CATALOG_CONFIGS[0].key);
  const [itemsByKey, setItemsByKey] = useState({});
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [newItemName, setNewItemName] = useState("");
  const [adding, setAdding] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState("");

  const activeCatalog = useMemo(
    () =>
      ACADEMIC_CATALOG_CONFIGS.find((c) => c.key === selectedKey) ||
      ACADEMIC_CATALOG_CONFIGS[0],
    [selectedKey],
  );

  const loadAllCatalogs = useCallback(async () => {
    setLoading(true);
    try {
      const results = await Promise.all(
        ACADEMIC_CATALOG_CONFIGS.map(async (cfg) => {
          const res = await authApis().get(`${cfg.listEndpoint}?include_usage=1`);
          const list = Array.isArray(res.data) ? res.data : res.data?.results || [];
          return [cfg.key, list];
        }),
      );
      setItemsByKey(Object.fromEntries(results));
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Không thể tải danh mục học thuật!"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAllCatalogs();
  }, [loadAllCatalogs]);

  const handleSelectCatalog = (key) => {
    setSelectedKey(key);
    setNewItemName("");
    setEditingId(null);
    setEditName("");
  };

  const activeItems = itemsByKey[activeCatalog.key] || [];

  const filteredCatalogs = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    if (!q) return ACADEMIC_CATALOG_CONFIGS;
    return ACADEMIC_CATALOG_CONFIGS.filter((cfg) => {
      const titleMatch = cfg.title.toLowerCase().includes(q);
      const itemMatch = (itemsByKey[cfg.key] || []).some((item) =>
        String(item.name || "").toLowerCase().includes(q),
      );
      return titleMatch || itemMatch;
    });
  }, [searchText, itemsByKey]);

  const handleAddItem = async () => {
    const name = cleanWhitespace(newItemName);
    if (!name) {
      message.warning("Vui lòng nhập tên giá trị!");
      return;
    }
    setAdding(true);
    try {
      const res = await authApis().post(activeCatalog.listEndpoint, { name });
      setItemsByKey((prev) => ({
        ...prev,
        [activeCatalog.key]: [...(prev[activeCatalog.key] || []), res.data],
      }));
      setNewItemName("");
      message.success(`Đã thêm "${res.data?.name || name}"!`);
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Không thể thêm giá trị mới!"));
    } finally {
      setAdding(false);
    }
  };

  const handleUpdateItem = async (itemId) => {
    const name = cleanWhitespace(editName);
    if (!name) {
      message.warning("Tên giá trị không được để trống!");
      return;
    }
    try {
      const res = await authApis().patch(activeCatalog.detailEndpoint(itemId), {
        name,
      });
      setItemsByKey((prev) => ({
        ...prev,
        [activeCatalog.key]: (prev[activeCatalog.key] || []).map((it) =>
          it.id === itemId ? res.data : it,
        ),
      }));
      setEditingId(null);
      setEditName("");
      message.success("Đã cập nhật thành công!");
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Không thể cập nhật giá trị!"));
    }
  };

  const handleDeleteItem = async (itemId) => {
    try {
      await authApis().delete(activeCatalog.detailEndpoint(itemId));
      setItemsByKey((prev) => ({
        ...prev,
        [activeCatalog.key]: (prev[activeCatalog.key] || []).filter(
          (it) => it.id !== itemId,
        ),
      }));
      message.success("Đã xóa giá trị!");
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Không thể xóa giá trị!"));
    }
  };

  const totalItemsCount = useMemo(
    () =>
      Object.values(itemsByKey).reduce(
        (sum, list) => sum + (Array.isArray(list) ? list.length : 0),
        0,
      ),
    [itemsByKey],
  );

  return (
    <Spin spinning={loading}>
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-[20px] items-start">
        <div className="lg:col-span-5 bg-white border border-[#e2e8f0] rounded-[12px] p-4 flex flex-col gap-3">
          <CleanInput
            placeholder="Tìm kiếm danh mục học thuật..."
            prefix={<SearchOutlined className="text-[#9ca3af]" />}
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            allowClear
            className="h-9 rounded-[8px]"
          />

          <div className="flex items-center justify-between text-[12px] px-0.5">
            <span className="text-[11px] font-bold uppercase tracking-wide text-[#9ca3af]">
              {`Danh mục học thuật (${filteredCatalogs.length})`}
            </span>
            <span className="font-medium text-[#6b7280]">
              {`Tổng ${totalItemsCount} giá trị`}
            </span>
          </div>

          <div className="flex flex-col gap-2.5">
            {filteredCatalogs.map((cfg) => {
              const list = itemsByKey[cfg.key] || [];
              const isActive = activeCatalog.key === cfg.key;
              const previewText =
                list.length > 0
                  ? list.map((it) => it.name).join(", ")
                  : "Chưa có giá trị nào";

              return (
                <div
                  key={cfg.key}
                  role="button"
                  tabIndex={0}
                  onClick={() => handleSelectCatalog(cfg.key)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      handleSelectCatalog(cfg.key);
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
                      {cfg.title}
                    </span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${
                        isActive
                          ? "bg-[#1890ff] text-white"
                          : "bg-[#f0fdf4] text-[#16a34a]"
                      }`}
                    >
                      {`${list.length} mục`}
                    </span>
                  </div>
                  <div className="text-[12px] text-[#6b7280] mt-1 truncate">
                    {previewText}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="lg:col-span-7 bg-white border-[1.5px] border-[#1890ff] rounded-[12px] p-[20px] flex flex-col gap-4">
          <div>
            <h2 className="text-[18px] font-bold text-[#1f2937] m-0">
              {activeCatalog.title}
            </h2>
            <p className="text-[12px] text-[#6b7280] mt-1 mb-0">
              {activeCatalog.description}
            </p>
          </div>

          <div className="bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] p-2.5 flex items-center gap-2.5">
            <CleanInput
              placeholder={activeCatalog.placeholder}
              value={newItemName}
              maxLength={activeCatalog.maxLength}
              onChange={(e) => setNewItemName(e.target.value)}
              onPressEnter={handleAddItem}
              className="flex-1 h-9 rounded-[8px] bg-white"
            />
            <Button
              type="primary"
              icon={<PlusOutlined />}
              loading={adding}
              onClick={handleAddItem}
              className="shrink-0 font-semibold"
            >
              Thêm giá trị
            </Button>
          </div>

          {activeItems.length === 0 ? (
            <div className="py-10 bg-[#f8fafc] rounded-[10px] border border-dashed border-[#cbd5e1]">
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Danh mục này chưa có giá trị nào. Hãy nhập ở ô phía trên để thêm mới."
              />
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {activeItems.map((item, idx) => {
                const isEditing = editingId === item.id;
                const usageCount = Number(item.usage_count || 0);
                const isInUse = usageCount > 0;

                return (
                  <div
                    key={item.id}
                    className={`flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-[8px] border transition-colors ${
                      isEditing
                        ? "bg-[#eff6ff]/60 border-[#1890ff]"
                        : "bg-white border-[#e2e8f0] hover:border-[#cbd5e1]"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 flex-1 min-w-0">
                      <span className="w-6 h-6 rounded-full bg-[#f1f5f9] text-[#64748b] text-[12px] font-semibold flex items-center justify-center shrink-0">
                        {idx + 1}
                      </span>
                      {isEditing ? (
                        <CleanInput
                          value={editName}
                          maxLength={activeCatalog.maxLength}
                          onChange={(e) => setEditName(e.target.value)}
                          onPressEnter={() => handleUpdateItem(item.id)}
                          className="flex-1 max-w-[380px] h-8 rounded-[6px]"
                          autoFocus
                        />
                      ) : (
                        <span className="text-[14px] font-medium text-[#1f2937] truncate">
                          {item.name}
                        </span>
                      )}
                      {!isEditing && (
                        <Tag
                          color={isInUse ? "blue" : "default"}
                          className="m-0 text-[11px] rounded-full shrink-0"
                        >
                          {isInUse
                            ? `Đang dùng (${usageCount} ${activeCatalog.usageUnit})`
                            : "Chưa dùng"}
                        </Tag>
                      )}
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {isEditing ? (
                        <>
                          <Button
                            type="text"
                            size="small"
                            onClick={() => handleUpdateItem(item.id)}
                            className="text-[#16a34a] font-semibold"
                          >
                            Lưu
                          </Button>
                          <Button
                            type="text"
                            size="small"
                            onClick={() => {
                              setEditingId(null);
                              setEditName("");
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
                              setEditingId(item.id);
                              setEditName(item.name);
                            }}
                            className="text-[#1890ff] font-semibold"
                          >
                            Sửa
                          </Button>
                          {isInUse ? (
                            <Tooltip
                              title={`Không thể xóa vì đang được sử dụng trong ${usageCount} ${activeCatalog.usageUnit}.`}
                            >
                              <span>
                                <Button type="text" size="small" danger disabled>
                                  Xóa
                                </Button>
                              </span>
                            </Tooltip>
                          ) : (
                            <Popconfirm
                              title="Xóa giá trị này?"
                              onConfirm={() => handleDeleteItem(item.id)}
                              okText="Xóa"
                              cancelText="Hủy"
                              okButtonProps={{ danger: true }}
                            >
                              <Button type="text" size="small" danger>
                                Xóa
                              </Button>
                            </Popconfirm>
                          )}
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="text-[12px] text-[#9ca3af] pt-1">
            Các mục đang được sử dụng trong đề cương được bảo vệ chống xóa để đảm bảo toàn vẹn dữ liệu.
          </div>
        </div>
      </div>
    </Spin>
  );
};

export default AcademicCatalogPanel;
