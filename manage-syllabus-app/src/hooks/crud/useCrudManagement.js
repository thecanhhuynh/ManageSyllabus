import { useState, useEffect, useCallback, useRef } from "react";
import { Form, message } from "antd";
import { cleanFormData } from "../../utils/stringUtils";
import { getApiErrorMessage } from "../../utils/apiMessage";

export const useCrudManagement = ({
  service,
  extraFilters = {},
  loadErrorText = "Lỗi tải dữ liệu",
  deleteErrorText = "Lỗi xóa dữ liệu!",
  validateBeforeSave,
  transformPayload,
  mapRecordToForm,
  debounceMs = 400,
}) => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [searchText, setSearchText] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [form] = Form.useForm();

  const filtersKey = JSON.stringify(extraFilters || {});
  const filtersRef = useRef(extraFilters || {});
  filtersRef.current = extraFilters || {};

  const loadItems = useCallback(
    async (targetPage = 1, query = searchText, filters = filtersRef.current) => {
      setLoading(true);
      try {
        const result = await service.list(targetPage, query, filters);
        setItems(result.items);
        setTotal(result.total);
        setPage(targetPage);
      } catch (err) {
        message.error(getApiErrorMessage(err, loadErrorText));
      } finally {
        setLoading(false);
      }
    },
    [service, loadErrorText, searchText],
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      loadItems(1, searchText, filtersRef.current);
    }, debounceMs);
    return () => clearTimeout(timer);
  }, [searchText, filtersKey, debounceMs, loadItems]);

  const openCreateModal = useCallback(() => {
    form.resetFields();
    setEditingId(null);
    setIsModalOpen(true);
  }, [form]);

  const openEditModal = useCallback(
    (record) => {
      const formValues = mapRecordToForm ? mapRecordToForm(record) : record;
      form.setFieldsValue(formValues);
      setEditingId(record?.id ?? null);
      setIsModalOpen(true);
    },
    [form, mapRecordToForm],
  );

  const closeModal = useCallback(() => {
    setIsModalOpen(false);
  }, []);

  const handleSave = useCallback(
    async (rawValues) => {
      const values = cleanFormData(rawValues);
      if (validateBeforeSave) {
        const validationError = validateBeforeSave(values, items);
        if (validationError) {
          message.error(validationError);
          return;
        }
      }
      const payload = transformPayload ? transformPayload(values) : values;
      try {
        if (values.id) {
          await service.update(values.id, payload);
          message.success("Cập nhật thành công!");
        } else {
          await service.create(payload);
          message.success("Thêm mới thành công!");
        }
        setIsModalOpen(false);
        await loadItems(page, searchText, filtersRef.current);
      } catch (err) {
        message.error(getApiErrorMessage(err));
      }
    },
    [service, items, page, searchText, validateBeforeSave, transformPayload, loadItems],
  );

  const handleDelete = useCallback(
    async (id) => {
      try {
        await service.remove(id);
        message.success("Xóa thành công!");
        await loadItems(page, searchText, filtersRef.current);
      } catch (err) {
        message.error(getApiErrorMessage(err, deleteErrorText));
      }
    },
    [service, page, searchText, deleteErrorText, loadItems],
  );

  const handlePageChange = useCallback(
    (nextPage) => {
      loadItems(nextPage, searchText, filtersRef.current);
    },
    [loadItems, searchText],
  );

  return {
    items,
    loading,
    page,
    total,
    searchText,
    setSearchText,
    isModalOpen,
    editingId,
    form,
    loadItems,
    openCreateModal,
    openEditModal,
    closeModal,
    handleSave,
    handleDelete,
    handlePageChange,
  };
};

export default useCrudManagement;
