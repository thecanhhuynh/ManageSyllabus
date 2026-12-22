import React, {useCallback, useEffect, useRef, useState} from "react";
import {useNavigate, useParams} from "react-router-dom";
import {authApis, endpoints} from "../../config/Apis";
import {
  Button,
  Table,
  message,
  DatePicker,
  Tag,
  Input,
  Modal,
  Space,
  Checkbox,
  Form,
  Tooltip,
} from "antd";
import {
  ArrowLeftOutlined,
  PlusOutlined,
  SaveOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  SearchOutlined,
  UndoOutlined,
  RedoOutlined,
} from "@ant-design/icons";
import dayjs from "dayjs";
import LazySelect from "../../components/common/LazySelect";
import useHistoryStack from "../../hooks/useHistoryStack";

const {RangePicker} = DatePicker;

const isRecordApproved = (record) =>
  Boolean(
    (record?.status === "Approved" || record?.is_approved) &&
    record?.approved_by,
  );

const extractApiError = (error, fallback) => {
  const data = error?.response?.data;
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (Array.isArray(data.err_msg)) return data.err_msg[0] || fallback;
  return data.err_msg || data.detail || fallback;
};

const validateEditionRange = (startD, endD, checkStartPast = true) => {
  if (!startD || !endD) {
    return "Vui lòng chọn đầy đủ cả thời gian bắt đầu và kết thúc!";
  }
  if (checkStartPast && startD.isBefore(dayjs().startOf("day"))) {
    return "Ngày bắt đầu không được nằm trong quá khứ!";
  }
  if (endD.isBefore(dayjs())) {
    return "Hạn kết thúc không được nằm trong quá khứ!";
  }
  if (!endD.isAfter(startD)) {
    return "Hạn kết thúc phải sau thời gian bắt đầu!";
  }
  if (endD.diff(startD, "day") < 3) {
    return "Thời hạn kết thúc phải cách thời gian bắt đầu tối thiểu 3 ngày theo quy định BR-03!";
  }
  return null;
};

/**
 * Trang quản lý danh sách đề cương theo chương trình đào tạo, cho phép tạo mới, phân công giảng viên và cập nhật hạn biên soạn.
 */
const SyllabusesProgram = () => {
  const params = useParams();
  const nav = useNavigate();
  const programId = params.programId;

  const [loading, setLoading] = useState(false);
  const [syllabuses, setSyllabuses] = useState([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [editingData, setEditingData] = useState({});
  const {
    pushSnapshot,
    undo,
    redo,
    reset: resetHistory,
    canUndo,
    canRedo,
  } = useHistoryStack(40);
  const editingDataRef = useRef(editingData);
  editingDataRef.current = editingData;

  useEffect(() => {
    resetHistory({});
  }, [resetHistory, programId, page]);

  const [lecturers, setLecturers] = useState([]);
  const [lecturerPage, setLecturerPage] = useState(1);
  const [lecturerQ, setLecturerQ] = useState("");
  const [hasNextLecturer, setHasNextLecturer] = useState(false);
  const lecturerSearchTimeoutRef = useRef(null);

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [activeSyllabusId, setActiveSyllabusId] = useState(null);

  const [selectedRowKeys, setSelectedRowKeys] = useState([]);
  const [isBulkModalOpen, setIsBulkModalOpen] = useState(false);
  const [bulkDates, setBulkDates] = useState(null);
  const [overwrite, setOverwrite] = useState(false);

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();

  /**
   * Tải danh sách giảng viên có phân trang và tìm kiếm để hiển thị trong modal phân công.
   */
  const loadLecturers = useCallback(async () => {
    try {
      setLoading(true);
      let url = `${endpoints["lecturers"]}?page=${lecturerPage}`;
      if (lecturerQ) url += `&q=${lecturerQ}`;
      const res = await authApis().get(url);
      if (res.status === 200) {
        if (lecturerPage === 1) setLecturers(res.data.results);
        else setLecturers((prev) => [...prev, ...res.data.results]);
        setHasNextLecturer(res.data.next !== null);
      }
    } catch (error) {
      message.error("Tải danh sách giảng viên thất bại");
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, [lecturerPage, lecturerQ]);

  /**
   * Tải danh sách đề cương thuộc chương trình đào tạo hiện tại theo trang và từ khóa tìm kiếm.
   * @param {number} [targetPage=page] - Số trang cần tải.
   * @param {string} [query=q] - Từ khóa lọc theo tên đề cương.
   */
  const loadSyllabuses = useCallback(
    async (targetPage = page, query = q) => {
      try {
        setLoading(true);
        let url = `${endpoints["syllabuses-programs"](programId)}?page=${targetPage}`;
        if (query.trim()) url += `&q=${encodeURIComponent(query.trim())}`;

        const res = await authApis().get(url);
        if (res.status === 200) {
          setSyllabuses(res.data.results || res.data || []);
          setTotal(
            res.data.count || (res.data.results ? res.data.results.length : 0),
          );
        }
      } catch (error) {
        console.error(error);
      } finally {
        setLoading(false);
      }
    },
    [programId, page, q],
  );

  useEffect(() => {
    let timer = setTimeout(() => {
      loadLecturers();
    }, 500);
    return () => clearTimeout(timer);
  }, [loadLecturers]);

  useEffect(() => {
    let timer = setTimeout(() => {
      loadSyllabuses();
    }, 500);
    return () => clearTimeout(timer);
  }, [loadSyllabuses]);

  useEffect(() => {
    setPage(1);
  }, [q]);

  useEffect(() => {
    setLecturerPage(1);
  }, [lecturerQ]);

  const commitEditingPatch = useCallback(
    (id, patch) => {
      const prev = editingDataRef.current;
      const next = {
        ...prev,
        [id]: {...prev[id], ...patch},
      };
      setEditingData(next);
      pushSnapshot(next);
    },
    [pushSnapshot],
  );

  const handleUndo = useCallback(() => {
    const previous = undo(editingDataRef.current);
    if (previous !== null) setEditingData(previous);
  }, [undo]);

  const handleRedo = useCallback(() => {
    const next = redo(editingDataRef.current);
    if (next !== null) setEditingData(next);
  }, [redo]);

  useEffect(() => {
    const onKeyDown = (e) => {
      const tag = (e.target?.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea") return;
      if (!(e.ctrlKey || e.metaKey)) return;
      const key = e.key.toLowerCase();
      if (key === "z" && !e.shiftKey) {
        e.preventDefault();
        handleUndo();
        return;
      }
      if (key === "y" || (key === "z" && e.shiftKey)) {
        e.preventDefault();
        handleRedo();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleUndo, handleRedo]);

  const handleDateFieldChange = (id, field, dateVal) => {
    const formatted = dateVal ? dateVal.format("YYYY-MM-DDTHH:mm:ss") : null;
    commitEditingPatch(id, {[field]: formatted});
  };

  const handleSelectLecturer = (lecturer) => {
    commitEditingPatch(activeSyllabusId, {
      lecturer_id: lecturer.id,
      lecturer_name_temp: `${lecturer.last_name} ${lecturer.first_name}`,
    });
    setIsModalOpen(false);
  };

  /**
   * Kiểm tra ràng buộc thời hạn và lưu thay đổi phân công giảng viên hoặc deadline cho một đề cương.
   * @param {object} record - Bản ghi đề cương cần lưu thay đổi.
   */
  const handleSave = async (record) => {
    const changes = editingData[record.id];
    if (!changes) return message.info("Không có thay đổi nào để lưu");

    try {
      const payload = {};
      if (changes.lecturer_id) payload.lecturer_id = changes.lecturer_id;

      const hasDateChange = "start_date" in changes || "end_date" in changes;
      if (hasDateChange) {
        const startRaw =
          "start_date" in changes
            ? changes.start_date
            : record.start_date_edition;
        const endRaw =
          "end_date" in changes ? changes.end_date : record.end_date_edition;
        const startD = startRaw ? dayjs(startRaw) : null;
        const endD = endRaw ? dayjs(endRaw) : null;
        const dateErr = validateEditionRange(
          startD,
          endD,
          "start_date" in changes,
        );
        if (dateErr) return message.error(dateErr);
        payload.start_date_edition = startD.format("YYYY-MM-DDTHH:mm:ss");
        payload.end_date_edition = endD.format("YYYY-MM-DDTHH:mm:ss");
      }

      await authApis().patch(
        `${endpoints["syllabuses"]}${record.id}/`,
        payload,
      );
      message.success(`Đã lưu phân công cho: ${record.name}`);

      const newEditingData = {...editingData};
      delete newEditingData[record.id];
      setEditingData(newEditingData);
      resetHistory(newEditingData);

      setPage(1);
      if (page === 1) loadSyllabuses();
    } catch (error) {
      message.error(extractApiError(error, "Lỗi khi lưu phân công"));
    }
  };

  const openCreateModal = () => {
    setIsCreateModalOpen(true);
  };

  /**
   * Kiểm tra trùng môn học, cảnh báo phân công liên khoa và tạo đề cương mới cho chương trình đào tạo.
   * @param {object} values - Dữ liệu biểu mẫu tạo đề cương.
   */
  const handleCreateSyllabus = async (values) => {
    const isSubjectDuplicate = syllabuses.some(
      (s) =>
        s.subject_id === values.subject_obj ||
        s.subject?.id === values.subject_obj,
    );
    if (isSubjectDuplicate) {
      return message.error(
        "Môn học này đã có đề cương trong chương trình đào tạo hiện tại!",
      );
    }

    const assignedLecturer = lecturers.find(
      (l) => l.user_id === values.lecturer_obj || l.id === values.lecturer_obj,
    );
    if (
      assignedLecturer?.faculty_id &&
      values.faculty_obj &&
      assignedLecturer.faculty_id !== values.faculty_obj
    ) {
      message.warning(
        "Lưu ý: Giảng viên được phân công thuộc Khoa khác với Khoa quản lý môn học này (Phân công liên khoa).",
      );
    }

    setCreating(true);
    try {
      const payload = {
        name: values.name,
        subject_obj: values.subject_obj,
        template_obj: values.template_obj,
        faculty_obj: values.faculty_obj,
        lecturer_obj: values.lecturer_obj,
        training_program_obj: parseInt(programId),
      };

      await authApis().post(endpoints["syllabuses"], payload);
      message.success("Tạo đề cương mới thành công!");

      setIsCreateModalOpen(false);
      form.resetFields();

      setPage(1);
      if (page === 1) loadSyllabuses();
    } catch (error) {
      message.error(error.response?.data?.err_msg || "Lỗi khi tạo đề cương");
      console.error(error);
    } finally {
      setCreating(false);
    }
  };

  const lecturerColumns = [
    {
      title: "STT",
      key: "stt",
      width: 70,
      render: (_, __, index) => (
        <span className="text-[#6b7280] font-medium">{index + 1}</span>
      ),
    },
    {
      title: "Giảng viên",
      render: (_, record) => (
        <span className="font-medium">{`${record.last_name} ${record.first_name}`}</span>
      ),
    },
    {title: "Khoa", dataIndex: "faculty_name"},
    {title: "Phòng", dataIndex: "room"},
    {
      title: "Thao tác",
      width: 90,
      render: (_, record) => (
        <Button
          type="primary"
          size="small"
          ghost
          onClick={() => handleSelectLecturer(record)}
        >
          Chọn
        </Button>
      ),
    },
  ];

  const rowSelection = {
    selectedRowKeys,
    onChange: (newSelectedRowKeys) => {
      setSelectedRowKeys(newSelectedRowKeys);
    },
  };

  /**
   * Áp dụng khoảng thời hạn biên soạn hàng loạt cho các đề cương đã chọn theo tùy chọn ghi đè.
   */
  const handleApplyBulkDeadline = async () => {
    if (!bulkDates || bulkDates.length < 2)
      return message.warning("Vui lòng chọn ngày");

    const bulkErr = validateEditionRange(bulkDates[0], bulkDates[1], true);
    if (bulkErr) return message.error(bulkErr);

    let finalIds = selectedRowKeys;
    if (!overwrite) {
      finalIds = selectedRowKeys.filter((id) => {
        const row = syllabuses.find((s) => s.id === id);
        return !row.edit_date;
      });
    }

    if (finalIds.length === 0) {
      message.info("Không có đề cương nào thỏa mãn điều kiện để cập nhật.");
      setIsBulkModalOpen(false);
      return;
    }

    try {
      const payload = {
        ids: finalIds,
        start_date: bulkDates[0].format("YYYY-MM-DDTHH:mm:ss"),
        end_date: bulkDates[1].format("YYYY-MM-DDTHH:mm:ss"),
      };

      await authApis().patch(
        `${endpoints["syllabuses"]}bulk-update-deadlines/`,
        payload,
      );
      message.success(`Đã cập nhật thời hạn biên soạn cho ${finalIds.length} đề cương.`);

      await loadSyllabuses();
      setIsBulkModalOpen(false);
      setSelectedRowKeys([]);
      setBulkDates(null);
    } catch (error) {
      message.error(extractApiError(error, "Lỗi cập nhật hàng loạt"));
    }
  };

  const columns = [
    {
      title: "STT",
      key: "stt",
      width: 52,
      align: "center",
      render: (_, __, index) => (
        <span className="text-[#6b7280] font-medium tabular-nums">
          {(page - 1) * 10 + index + 1}
        </span>
      ),
    },
    {
      title: "Đề cương",
      render: (_, record) => (
        <div className="min-w-[200px] flex flex-col gap-0.5">
          <div className="font-semibold text-[#1890ff] leading-snug">
            {record.name}
          </div>
          <div className="text-xs text-[#4b5563]">{record.subject_name}</div>
          <Tooltip title={record.edit_date || "Chưa có thông tin cập nhật"}>
            <span className="text-[11px] text-[#9ca3af] italic truncate max-w-[300px] block">
              {record.edit_date || "Chưa có thông tin cập nhật"}
            </span>
          </Tooltip>
        </div>
      ),
    },
    {
      title: "Trạng thái",
      dataIndex: "status",
      width: 128,
      render: (status, record) => {
        const isApproved =
          (status === "Approved" || record?.is_approved) && record?.approved_by;
        if (isApproved) {
          const approverInfo = record?.approved_by_name
            ? `Được phê duyệt bởi ${record.approved_by_name}${record.approved_date ? ` lúc ${record.approved_date}` : ""}`
            : "Đề cương đã được phê duyệt";
          return (
            <Tooltip title={approverInfo}>
              <Tag
                color="green"
                icon={<CheckCircleOutlined />}
                className="m-0 whitespace-nowrap"
              >
                Đã phê duyệt
              </Tag>
            </Tooltip>
          );
        }
        if (status === "Submitted") {
          return (
            <Tag
              color="blue"
              icon={<ClockCircleOutlined />}
              className="m-0 whitespace-nowrap"
            >
              Chờ phê duyệt
            </Tag>
          );
        }
        return (
          <Tag
            color="orange"
            icon={<ClockCircleOutlined />}
            className="m-0 whitespace-nowrap"
          >
            Bản nháp
          </Tag>
        );
      },
    },
    {
      title: "Giảng viên phụ trách",
      width: 220,
      render: (_, record) => {
        const isApproved = isRecordApproved(record);
        const editData = editingData[record.id];
        const displayName =
          editData?.lecturer_name_temp ||
          record.lecturer_name ||
          "Chưa phân công";
        const isUnassigned = displayName === "Chưa phân công";

        return (
          <div className="flex items-center justify-between gap-2 bg-[#f8fafc] px-2.5 py-1 rounded-md border border-[#e2e8f0]">
            <Tooltip title={displayName}>
              <span
                className={`text-[13px] min-w-0 flex-1 truncate ${
                  isUnassigned
                    ? "text-[#9ca3af] italic"
                    : "font-medium text-[#1f2937]"
                }`}
              >
                {displayName}
              </span>
            </Tooltip>
            <Tooltip
              title={
                isApproved
                  ? "Đề cương đã phê duyệt — cần hủy duyệt trước khi thay đổi"
                  : undefined
              }
            >
              <Button
                size="small"
                disabled={isApproved}
                className="shrink-0 text-xs"
                onClick={() => {
                  setActiveSyllabusId(record.id);
                  setIsModalOpen(true);
                }}
              >
                Phân công
              </Button>
            </Tooltip>
          </div>
        );
      },
    },
    {
      title: "Thời hạn biên soạn",
      width: 248,
      render: (_, record) => {
        const isApproved = isRecordApproved(record);
        const editRow = editingData[record.id];
        const startRaw =
          editRow && "start_date" in editRow
            ? editRow.start_date
            : record.start_date_edition;
        const endRaw =
          editRow && "end_date" in editRow
            ? editRow.end_date
            : record.end_date_edition;
        const todayStart = dayjs().startOf("day");
        const minEndDay = startRaw
          ? dayjs(startRaw).startOf("day").isAfter(todayStart)
            ? dayjs(startRaw).startOf("day")
            : todayStart
          : todayStart;

        return (
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-medium text-[#6b7280] w-7 shrink-0">
                Từ:
              </span>
              <DatePicker
                size="small"
                disabled={isApproved}
                className="flex-1 min-w-0"
                showTime={{format: "HH:mm"}}
                format="DD/MM/YY HH:mm"
                placeholder="Bắt đầu"
                disabledDate={(current) => current && current < todayStart}
                value={startRaw ? dayjs(startRaw) : null}
                onChange={(val) =>
                  handleDateFieldChange(record.id, "start_date", val)
                }
              />
            </div>
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-medium text-[#6b7280] w-7 shrink-0">
                Đến:
              </span>
              <DatePicker
                size="small"
                disabled={isApproved}
                className="flex-1 min-w-0"
                showTime={{format: "HH:mm"}}
                format="DD/MM/YY HH:mm"
                placeholder="Kết thúc"
                disabledDate={(current) => current && current < minEndDay}
                value={endRaw ? dayjs(endRaw) : null}
                onChange={(val) =>
                  handleDateFieldChange(record.id, "end_date", val)
                }
              />
            </div>
          </div>
        );
      },
    },
    {
      title: "Thao tác",
      width: 84,
      align: "center",
      render: (_, record) => {
        const isApproved = isRecordApproved(record);
        return (
          <Button
            type="primary"
            icon={<SaveOutlined />}
            size="small"
            disabled={isApproved || !editingData[record.id]}
            onClick={() => handleSave(record)}
          >
            Lưu
          </Button>
        );
      },
    },
  ];

  return (
    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs">
      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-3">
          <Button
            type="text"
            icon={<ArrowLeftOutlined className="text-lg" />}
            onClick={() => nav("/admin/training-programs")}
            className="text-gray-500 hover:text-blue-600 hover:bg-blue-50"
          />
          <h2 className="text-xl font-bold text-gray-700 m-0">
            Phân công biên soạn - CTĐT #{programId}
          </h2>
        </div>

        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={openCreateModal}
          className="h-9 px-4 rounded-lg"
        >
          Thêm đề cương
        </Button>
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="w-full max-w-md">
          <Input
            placeholder="Tìm kiếm theo tên đề cương..."
            prefix={<SearchOutlined className="text-gray-400" />}
            allowClear
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-1.5">
          <Tooltip title="Hoàn tác (Ctrl+Z)">
            <Button
              size="small"
              icon={<UndoOutlined />}
              disabled={!canUndo}
              onClick={handleUndo}
              className="h-8 px-2.5 rounded-md"
            >
              Hoàn tác
            </Button>
          </Tooltip>
          <Tooltip title="Làm lại (Ctrl+Y)">
            <Button
              size="small"
              icon={<RedoOutlined />}
              disabled={!canRedo}
              onClick={handleRedo}
              className="h-8 px-2.5 rounded-md"
            >
              Làm lại
            </Button>
          </Tooltip>
        </div>
      </div>

      {selectedRowKeys.length > 0 && (
        <div className="bg-blue-50 border border-blue-200 p-3 mb-4 rounded flex justify-between items-center transition-all">
          <span className="text-blue-700 font-medium">
            Đã chọn: {selectedRowKeys.length} đề cương
          </span>
          <Space>
            <Button
              type="primary"
              size="small"
              onClick={() => setIsBulkModalOpen(true)}
            >
              Đặt deadline
            </Button>
          </Space>
        </div>
      )}

      <Table
        size="middle"
        rowSelection={rowSelection}
        columns={columns}
        dataSource={syllabuses}
        rowKey="id"
        loading={loading}
        pagination={{
          current: page,
          pageSize: 10,
          total: total,
          showTotal: (t) => `Tổng cộng ${t} đề cương`,
          showSizeChanger: false,
          onChange: (p) => {
            setPage(p);
            loadSyllabuses(p, q);
          },
        }}
        scroll={{x: 960}}
      />
      <Modal
        title="Tạo đề cương mới"
        open={isCreateModalOpen}
        onCancel={() => {
          setIsCreateModalOpen(false);
          form.resetFields();
        }}
        footer={null}
        destroyOnHidden
      >
        <Form layout="vertical" form={form} onFinish={handleCreateSyllabus}>
          <Form.Item
            label="Tên đề cương"
            name="name"
            rules={[{required: true, message: "Vui lòng nhập tên đề cương!"}]}
          >
            <Input placeholder="Nhập tên đề cương..." />
          </Form.Item>

          <Form.Item
            label="Môn học"
            name="subject_obj"
            rules={[{required: true, message: "Vui lòng chọn môn học!"}]}
          >
            <LazySelect
              endpoint={endpoints["subjects"]}
              placeholder="Chọn môn học"
              labelField={(sub) => `${sub.name} - ${sub.code}`}
            />
          </Form.Item>

          <Form.Item
            label="Mẫu đề cương"
            name="template_obj"
            rules={[{required: true, message: "Vui lòng chọn mẫu đề cương!"}]}
          >
            <LazySelect
              endpoint={endpoints["templates"]}
              placeholder="Chọn mẫu đề cương"
              labelField={(tpl) => `${tpl.name} (v${tpl.version})`}
            />
          </Form.Item>

          <Form.Item
            label="Khoa phụ trách"
            name="faculty_obj"
            rules={[{required: true, message: "Vui lòng chọn khoa!"}]}
          >
            <LazySelect
              endpoint={endpoints["faculties"]}
              placeholder="Chọn khoa"
            />
          </Form.Item>

          <Form.Item
            label="Giảng viên phụ trách"
            name="lecturer_obj"
            rules={[{required: true, message: "Vui lòng chọn giảng viên!"}]}
          >
            <LazySelect
              endpoint={endpoints["lecturers"]}
              placeholder="Chọn giảng viên"
              labelField={(lec) =>
                `${lec.last_name || ""} ${lec.first_name || ""}`.trim() ||
                lec.name
              }
            />
          </Form.Item>

          <Form.Item className="text-right mb-0">
            <Space>
              <Button onClick={() => setIsCreateModalOpen(false)}>Hủy</Button>
              <Button type="primary" htmlType="submit" loading={creating}>
                Xác nhận tạo
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="Đặt deadline hàng loạt"
        open={isBulkModalOpen}
        onOk={handleApplyBulkDeadline}
        onCancel={() => setIsBulkModalOpen(false)}
        okText="Áp dụng"
        cancelText="Hủy"
        destroyOnHidden
      >
        <div className="flex flex-col gap-4 mt-4">
          <div>
            <div className="mb-1 font-medium">Khoảng thời gian:</div>
            <RangePicker
              className="w-full"
              showTime
              disabledDate={(current) =>
                current && current < dayjs().startOf("day")
              }
              onChange={(dates) => setBulkDates(dates)}
            />
          </div>

          <div>
            <div className="mb-2 font-medium">Tùy chọn ghi đè:</div>
            <Space direction="vertical">
              <Checkbox
                checked={overwrite}
                onChange={(e) => setOverwrite(e.target.checked)}
              >
                Ghi đè deadline cũ (nếu có)
              </Checkbox>
              <Checkbox
                checked={!overwrite}
                onChange={(e) => setOverwrite(!e.target.checked)}
              >
                Bỏ qua các đề cương đã có deadline
              </Checkbox>
            </Space>
          </div>
        </div>
      </Modal>

      <Modal
        title="Chọn giảng viên phụ trách"
        open={isModalOpen}
        onCancel={() => setIsModalOpen(false)}
        footer={null}
        width={800}
        destroyOnHidden
      >
        <div className="mb-4">
          <Input.Search
            placeholder="Tìm kiếm giảng viên (Tên, Email, Username)..."
            allowClear
            onSearch={(value) => {
              setLecturerQ(value);
              setLecturerPage(1);
            }}
            onChange={(e) => {
              if (lecturerSearchTimeoutRef.current)
                clearTimeout(lecturerSearchTimeoutRef.current);
              lecturerSearchTimeoutRef.current = setTimeout(() => {
                setLecturerQ(e.target.value);
                setLecturerPage(1);
              }, 500);
            }}
          />
        </div>

        <Table
          columns={lecturerColumns}
          dataSource={lecturers}
          rowKey="id"
          pagination={false}
          size="small"
          scroll={{y: 400}}
          loading={loading && lecturerPage === 1}
        />

        {hasNextLecturer && (
          <div className="mt-4 flex justify-center">
            <Button
              type="default"
              onClick={() => setLecturerPage((prev) => prev + 1)}
              loading={loading}
            >
              Tải thêm giảng viên
            </Button>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default SyllabusesProgram;
