import React, {useEffect, useState, useCallback, useMemo} from "react";
import {Table, Button, Input, Tooltip, Modal, message, Tag} from "antd";
import {
  EyeOutlined,
  FilePdfOutlined,
  FileWordOutlined,
  SearchOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
  ClearOutlined,
} from "@ant-design/icons";
import dayjs from "dayjs";
import {useNavigate, useSearchParams} from "react-router-dom";
import {DashboardHeader, WarningAlert} from "../../components/common";
import {useAuth} from "../../config/contexts/MyContext";
import {authApis, endpoints} from "../../config/Apis";
import SignatureService from "../../services/signatureService";
import {getApiErrorMessage, getApiSuccessMessage} from "../../utils/apiMessage";
import {exportSyllabusFile} from "../../utils/exportFileHelper";
import {resolveMediaUrl} from "../../utils/mediaUtils";
import MySpinner from "../../components/common/LoadingSpinner";
import LazySelect from "../../components/common/LazySelect";

const isSyllabusApproved = (item) =>
  Boolean(item?.is_approved || item?.status === "Approved");

const isSyllabusSubmitted = (item) =>
  item?.status === "Submitted" && !isSyllabusApproved(item);

const canUserApproveRecord = (record, user) => {
  const isAdmin = Boolean(user?.is_superuser || user?.user_role === "admin");
  if (isAdmin) return true;
  const isSelfAuthored = Boolean(
    (record.lecturer_id &&
      (record.lecturer_id === user?.lecturer?.id ||
        record.lecturer_id === user?.id)) ||
    (record.lecturer?.id && record.lecturer.id === user?.lecturer?.id) ||
    (record.lecturer?.user?.id && record.lecturer.user.id === user?.id),
  );
  return !isSelfAuthored;
};

const formatDisplayDate = (record) => {
  const raw = record?.approved_date || record?.updated_at || record?.created_at;
  if (!raw) return "—";
  const parsed = dayjs(raw);
  return parsed.isValid() ? parsed.format("DD/MM/YYYY") : String(raw);
};

const FacultyApprovals = () => {
  const {user, isFacultyLeader, homeRoute} = useAuth();
  const nav = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [loading, setLoading] = useState(false);
  const [hasLoaded, setHasLoaded] = useState(false);
  const [syllabuses, setSyllabuses] = useState([]);
  const [searchText, setSearchText] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [programFilter, setProgramFilter] = useState("ALL");
  const [subjectFilter, setSubjectFilter] = useState("ALL");
  const [lecturerFilter, setLecturerFilter] = useState("ALL");

  const [selectedRowKeys, setSelectedRowKeys] = useState([]);
  const [selectedSyllabus, setSelectedSyllabus] = useState(null);
  const [approveModalOpen, setApproveModalOpen] = useState(false);
  const [batchModalOpen, setBatchModalOpen] = useState(false);
  const [leaderSignature, setLeaderSignature] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [exportingKey, setExportingKey] = useState(null);
  const [unapproveModal, setUnapproveModal] = useState({
    open: false,
    record: null,
    reason: "",
    loading: false,
  });

  const facultyName =
    user?.lecturer?.faculty?.name || "Khoa Công nghệ Thông tin";

  const isFilterActive =
    searchText.trim() !== "" ||
    statusFilter !== "ALL" ||
    programFilter !== "ALL" ||
    subjectFilter !== "ALL" ||
    lecturerFilter !== "ALL";

  const handleResetFilters = () => {
    setSearchText("");
    setStatusFilter("ALL");
    setProgramFilter("ALL");
    setSubjectFilter("ALL");
    setLecturerFilter("ALL");
  };

  const loadSyllabuses = useCallback(async () => {
    try {
      setLoading(true);
      const res = await authApis().get(endpoints["syllabuses"], {
        params: {page_size: 1000},
      });
      const list = res.data?.results || res.data || [];
      setSyllabuses(list);
      setHasLoaded(true);
    } catch (err) {
      console.error(err);
      message.error("Lỗi khi tải danh sách đề cương của Khoa!");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSyllabuses();
  }, [loadSyllabuses]);

  const filteredData = useMemo(() => {
    let result = [...syllabuses];

    if (statusFilter !== "ALL") {
      result = result.filter((item) => {
        if (statusFilter === "Approved") return isSyllabusApproved(item);
        if (statusFilter === "Submitted") return isSyllabusSubmitted(item);
        if (statusFilter === "Draft") {
          return (
            (!item.status || item.status === "Draft") &&
            !isSyllabusApproved(item)
          );
        }
        return true;
      });
    }

    if (programFilter !== "ALL") {
      result = result.filter((item) =>
        (item.training_programs || []).some(
          (tp) => String(tp.id) === String(programFilter),
        ),
      );
    }

    if (subjectFilter !== "ALL") {
      result = result.filter(
        (item) =>
          String(item.subject?.id || item.subject_id) === String(subjectFilter),
      );
    }

    if (lecturerFilter !== "ALL") {
      result = result.filter(
        (item) =>
          String(item.lecturer?.id || item.lecturer_id) ===
          String(lecturerFilter),
      );
    }

    if (searchText.trim()) {
      const q = searchText.toLowerCase().trim();
      result = result.filter((item) => {
        const name = (item.name || "").toLowerCase();
        const subName = (
          item.subject?.name ||
          item.subject_name ||
          ""
        ).toLowerCase();
        const subCode = (item.subject?.code || "").toLowerCase();
        const lecName =
          `${item.lecturer?.last_name || ""} ${item.lecturer?.first_name || ""}`.toLowerCase();
        const tpNames = (item.training_programs || [])
          .map((tp) => `${tp.name} ${tp.academic_year}`)
          .join(" ")
          .toLowerCase();
        return (
          name.includes(q) ||
          subName.includes(q) ||
          subCode.includes(q) ||
          lecName.includes(q) ||
          tpNames.includes(q)
        );
      });
    }

    return result;
  }, [
    syllabuses,
    statusFilter,
    programFilter,
    subjectFilter,
    lecturerFilter,
    searchText,
  ]);

  const eligiblePendingRecords = useMemo(
    () =>
      syllabuses.filter(
        (item) => isSyllabusSubmitted(item) && canUserApproveRecord(item, user),
      ),
    [syllabuses, user],
  );

  const batchTargets = useMemo(() => {
    if (selectedRowKeys.length > 0) {
      const keySet = new Set(selectedRowKeys);
      return eligiblePendingRecords.filter((item) => keySet.has(item.id));
    }
    return eligiblePendingRecords;
  }, [eligiblePendingRecords, selectedRowKeys]);

  const loadLeaderSignature = async () => {
    try {
      const data = await SignatureService.getUserSignature();
      setLeaderSignature(data?.signature_url || null);
    } catch (err) {
      console.error("Lỗi tải chữ ký:", err);
    }
  };

  const handleOpenApproveModal = useCallback(async (record) => {
    setSelectedSyllabus(record);
    setApproveModalOpen(true);
    await loadLeaderSignature();
  }, []);

  useEffect(() => {
    const approveId = searchParams.get("approveId");
    if (!approveId || !hasLoaded) return;

    const target = syllabuses.find((s) => String(s.id) === String(approveId));
    const next = new URLSearchParams(searchParams);
    next.delete("approveId");
    setSearchParams(next, {replace: true});

    if (target) {
      handleOpenApproveModal(target);
    }
  }, [
    searchParams,
    setSearchParams,
    syllabuses,
    hasLoaded,
    handleOpenApproveModal,
  ]);

  const handlePreviewBeforeApprove = () => {
    if (!selectedSyllabus?.id) return;
    const returnUrl = `/approvals?approveId=${selectedSyllabus.id}`;
    window.history.replaceState(window.history.state, "", returnUrl);
    nav(
      `/syllabuses/${selectedSyllabus.id}?preview=1&returnUrl=${encodeURIComponent(returnUrl)}`,
    );
  };

  const handleOpenBatchApprove = async () => {
    if (batchTargets.length === 0) {
      message.info(
        "Hiện không có đề cương chờ phê duyệt nào phù hợp để ký duyệt hàng loạt.",
      );
      return;
    }
    setBatchModalOpen(true);
    await loadLeaderSignature();
  };

  const handleConfirmApprove = async () => {
    if (!selectedSyllabus?.id) return;
    try {
      setActionLoading(true);
      const res = await SignatureService.approveSyllabus(selectedSyllabus.id);
      message.success(
        getApiSuccessMessage(
          res,
          `Đã phê duyệt đề cương: ${selectedSyllabus.name || selectedSyllabus.id}`,
        ),
      );
      setApproveModalOpen(false);
      setSelectedSyllabus(null);
      await loadSyllabuses();
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi phê duyệt đề cương!"));
    } finally {
      setActionLoading(false);
    }
  };

  const handleConfirmBatchApprove = async () => {
    if (batchTargets.length === 0) return;
    setActionLoading(true);
    let successCount = 0;
    let failCount = 0;
    try {
      for (const item of batchTargets) {
        try {
          await SignatureService.approveSyllabus(item.id);
          successCount += 1;
        } catch {
          failCount += 1;
        }
      }
      if (successCount > 0) {
        message.success(`Đã ký duyệt thành công ${successCount} đề cương.`);
      }
      if (failCount > 0) {
        message.warning(
          `${failCount} đề cương không thể ký duyệt, vui lòng kiểm tra lại.`,
        );
      }
      setBatchModalOpen(false);
      setSelectedRowKeys([]);
      await loadSyllabuses();
    } finally {
      setActionLoading(false);
    }
  };

  const handleOpenUnapprove = (record) => {
    setUnapproveModal({open: true, record, reason: "", loading: false});
  };

  const handleConfirmUnapprove = async () => {
    const {record, reason} = unapproveModal;
    if (!record?.id) return;
    if (!reason.trim()) {
      message.warning("Vui lòng nhập lý do hoặc ghi chú yêu cầu chỉnh sửa!");
      return;
    }
    try {
      setUnapproveModal((prev) => ({...prev, loading: true}));
      const res = await SignatureService.unapproveSyllabus(
        record.id,
        reason.trim(),
      );
      message.success(
        getApiSuccessMessage(
          res,
          `Đã chuyển đề cương #${record.id} về Bản nháp để giảng viên chỉnh sửa.`,
        ),
      );
      setUnapproveModal({
        open: false,
        record: null,
        reason: "",
        loading: false,
      });
      await loadSyllabuses();
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi gửi yêu cầu chỉnh sửa!"));
      setUnapproveModal((prev) => ({...prev, loading: false}));
    }
  };

  const handleExportFile = async (record, fileType = "docx") => {
    if (!isSyllabusApproved(record)) {
      message.warning(
        "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất tệp chính thức.",
      );
      return;
    }
    const activeKey = `${record.id}_${fileType}`;
    await exportSyllabusFile({
      syllabusId: record.id,
      fileType,
      onStart: () => setExportingKey(activeKey),
      onFinish: () => setExportingKey(null),
    });
  };

  const countTotal = syllabuses.length;
  const countApproved = syllabuses.filter(isSyllabusApproved).length;
  const countSubmitted = syllabuses.filter(isSyllabusSubmitted).length;
  const countDraft = countTotal - countApproved - countSubmitted;

  const statusTabs = [
    {key: "ALL", label: `Tất cả (${countTotal})`},
    {key: "Submitted", label: `Chờ phê duyệt (${countSubmitted})`},
    {key: "Approved", label: `Đã phê duyệt (${countApproved})`},
    {key: "Draft", label: `Bản nháp (${countDraft})`},
  ];

  const columns = [
    {
      title: "Mã HP",
      dataIndex: ["subject", "code"],
      key: "code",
      width: 115,
      render: (code) => (
        <span className="text-[13px] font-semibold text-[#1890ff]">
          {code || "Chưa có"}
        </span>
      ),
    },
    {
      title: "Đề cương trình duyệt",
      key: "name",
      render: (_, record) => (
        <div className="min-w-0">
          <div className="text-[14px] font-bold text-[#1f2937] leading-snug">
            {record.name || record.subject?.name || "Đề cương chi tiết"}
          </div>
          {record.training_programs && record.training_programs.length > 0 && (
            <div className="mt-1 flex flex-wrap gap-1">
              {record.training_programs.map((tp) => (
                <Tag
                  key={tp.id}
                  className="m-0 text-[11px] rounded-[6px] bg-[#f8fafc] border-[#e2e8f0] text-[#4b5563]"
                >
                  {tp.name} ({tp.academic_year})
                </Tag>
              ))}
            </div>
          )}
        </div>
      ),
    },
    {
      title: "Giảng viên",
      key: "lecturer",
      width: 210,
      render: (_, record) => {
        const lec = record.lecturer;
        const name =
          `${lec?.last_name || ""} ${lec?.first_name || ""}`.trim() ||
          record.lecturer_name ||
          "Chưa phân công";
        return (
          <div>
            <div className="text-[13px] font-medium text-[#374151]">{name}</div>
            <div className="text-[11px] text-[#6b7280] mt-0.5">
              {lec?.has_signature ? "Đã có chữ ký số" : "Chưa có chữ ký"}
            </div>
          </div>
        );
      },
    },
    {
      title: "Ngày gửi",
      key: "date",
      width: 120,
      render: (_, record) => (
        <span className="text-[13px] text-[#4b5563]">
          {formatDisplayDate(record)}
        </span>
      ),
    },
    {
      title: "Trạng thái",
      key: "status",
      width: 155,
      render: (_, record) => {
        if (isSyllabusApproved(record)) {
          return (
            <Tooltip
              title={`Đã duyệt bởi: ${record.approved_by_name || "Lãnh đạo Khoa"}`}
            >
              <span className="inline-flex items-center px-3 py-0.5 rounded-full text-[12px] font-semibold bg-[#f0fdf4] text-[#16a34a] border border-[#22c55e]">
                Đã phê duyệt
              </span>
            </Tooltip>
          );
        }
        if (record.status === "Submitted") {
          return (
            <span className="inline-flex items-center px-3 py-0.5 rounded-full text-[12px] font-semibold bg-[#fffbeb] text-[#d97706] border border-[#f59e0b]">
              Chờ phê duyệt
            </span>
          );
        }
        return (
          <span className="inline-flex items-center px-3 py-0.5 rounded-full text-[12px] font-medium bg-[#f8fafc] text-[#6b7280] border border-[#cbd5e1]">
            Bản nháp
          </span>
        );
      },
    },
    {
      title: "Quyết định",
      key: "actions",
      width: 300,
      fixed: "right",
      render: (_, record) => {
        const approved = isSyllabusApproved(record);
        const submitted = isSyllabusSubmitted(record);
        const canApprove = canUserApproveRecord(record, user);

        return (
          <div className="flex items-center gap-2 whitespace-nowrap">
            <Button
              size="small"
              onClick={() =>
                nav(
                  `/syllabuses/${record.id}?preview=1&returnUrl=${encodeURIComponent("/approvals")}`,
                )
              }
              className="h-8 px-3 rounded-[8px] font-semibold text-[#1f2937] border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
            >
              Xem trước
            </Button>

            {submitted && (
              <>
                <Tooltip
                  title={
                    !canApprove
                      ? "Bạn là giảng viên biên soạn đề cương này nên không thể tự phê duyệt."
                      : "Ký duyệt đề cương"
                  }
                >
                  <span>
                    <Button
                      size="small"
                      type="primary"
                      disabled={!canApprove}
                      style={{
                        backgroundColor: canApprove ? "#16a34a" : undefined,
                        borderColor: canApprove ? "#16a34a" : undefined,
                      }}
                      onClick={() => handleOpenApproveModal(record)}
                      className="h-8 px-3 rounded-[8px] font-semibold"
                    >
                      Phê duyệt
                    </Button>
                  </span>
                </Tooltip>

                <Button
                  size="small"
                  danger
                  onClick={() => handleOpenUnapprove(record)}
                  className="h-8 px-3 rounded-[8px] font-semibold"
                >
                  Từ chối
                </Button>
              </>
            )}

            {approved && (
              <>
                <Tooltip title="Xuất tệp Word chính thức">
                  <Button
                    size="small"
                    icon={<FileWordOutlined />}
                    loading={exportingKey === `${record.id}_docx`}
                    onClick={() => handleExportFile(record, "docx")}
                    className="h-8 px-3 rounded-[8px] font-medium"
                  >
                    Word
                  </Button>
                </Tooltip>
                <Tooltip title="Xuất tệp PDF chính thức">
                  <Button
                    size="small"
                    icon={<FilePdfOutlined />}
                    loading={exportingKey === `${record.id}_pdf`}
                    onClick={() => handleExportFile(record, "pdf")}
                    className="h-8 px-3 rounded-[8px] font-medium"
                    style={{color: "#dc2626", borderColor: "#dc2626"}}
                  >
                    PDF
                  </Button>
                </Tooltip>
                <Tooltip title="Hủy phê duyệt và yêu cầu giảng viên chỉnh sửa">
                  <Button
                    size="small"
                    danger
                    onClick={() => handleOpenUnapprove(record)}
                    className="h-8 px-3 rounded-[8px] font-medium"
                  >
                    Yêu cầu sửa
                  </Button>
                </Tooltip>
              </>
            )}
          </div>
        );
      },
    },
  ];

  if (!isFacultyLeader) {
    return (
      <div className="bg-white border border-[#e2e8f0] rounded-[12px] p-8 text-center max-w-[560px] mx-auto mt-6">
        <h2 className="text-[18px] font-bold text-[#dc2626] m-0 mb-2">
          Bạn không có quyền truy cập trang này
        </h2>
        <p className="text-[14px] text-[#6b7280] mb-4">
          Chỉ Lãnh đạo Khoa (Trưởng khoa, Phó trưởng khoa) mới có quyền phê
          duyệt đề cương.
        </p>
        <Button
          type="primary"
          onClick={() => nav(homeRoute)}
          className="h-9 px-4 rounded-[8px]"
        >
          Quay về Trang chủ
        </Button>
      </div>
    );
  }

  const facultyQuickStats = hasLoaded
    ? [
        facultyName,
        `${countSubmitted} đề cương chờ duyệt`,
        `${countApproved} đã phê duyệt`,
      ]
    : [];

  return (
    <div className="w-full pb-10">
      <DashboardHeader
        className="mb-6"
        stats={facultyQuickStats}
        extraActions={
          <Button
            icon={<ReloadOutlined />}
            onClick={loadSyllabuses}
            loading={loading}
            className="h-10 px-4 rounded-[8px] font-medium"
          >
            Làm mới
          </Button>
        }
        primaryAction={{
          label: `Ký duyệt (${batchTargets.length})`,
          icon: <SafetyCertificateOutlined />,
          onClick: handleOpenBatchApprove,
          disabled: batchTargets.length === 0,
          style:
            batchTargets.length > 0
              ? {backgroundColor: "#16a34a", borderColor: "#16a34a"}
              : undefined,
        }}
      />

      <div className="bg-white border border-[#e2e8f0] rounded-[12px] p-4 mb-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {statusTabs.map((tab) => {
              const isSelected = statusFilter === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setStatusFilter(tab.key)}
                  className={`px-3.5 py-1.5 text-[13px] rounded-[8px] transition-colors cursor-pointer select-none ${
                    isSelected
                      ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                      : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          {isFilterActive && (
            <Button
              type="link"
              size="small"
              icon={<ClearOutlined />}
              onClick={handleResetFilters}
              className="p-0 h-auto text-[12px]"
            >
              Đặt lại bộ lọc ({filteredData.length}/{syllabuses.length})
            </Button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <Input
            placeholder="Tìm mã HP, tên đề cương, giảng viên..."
            prefix={<SearchOutlined className="text-[#9ca3af]" />}
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            allowClear
            className="h-9 rounded-[8px]"
          />
          <LazySelect
            endpoint={endpoints["training-programs"]}
            value={programFilter === "ALL" ? undefined : programFilter}
            onChange={(val) => setProgramFilter(val || "ALL")}
            placeholder="Chương trình đào tạo"
            labelField={(p) => `${p.name} (${p.academic_year})`}
            className="w-full"
            allowClear
          />
          <LazySelect
            endpoint={endpoints["subjects"]}
            value={subjectFilter === "ALL" ? undefined : subjectFilter}
            onChange={(val) => setSubjectFilter(val || "ALL")}
            placeholder="Môn học / Học phần"
            labelField={(s) => (s.code ? `${s.code} - ${s.name}` : s.name)}
            className="w-full"
            allowClear
          />
          <LazySelect
            endpoint={endpoints["lecturers"]}
            value={lecturerFilter === "ALL" ? undefined : lecturerFilter}
            onChange={(val) => setLecturerFilter(val || "ALL")}
            placeholder="Giảng viên biên soạn"
            labelField={(l) =>
              `${l.last_name || ""} ${l.first_name || ""}`.trim() || l.name
            }
            className="w-full"
            allowClear
          />
        </div>
      </div>

      <div className="bg-white border border-[#e2e8f0] rounded-[12px] overflow-hidden">
        {loading ? (
          <div className="p-10">
            <MySpinner />
          </div>
        ) : (
          <Table
            columns={columns}
            dataSource={filteredData}
            rowKey="id"
            rowSelection={{
              selectedRowKeys,
              onChange: setSelectedRowKeys,
              getCheckboxProps: (record) => ({
                disabled: !(
                  isSyllabusSubmitted(record) &&
                  canUserApproveRecord(record, user)
                ),
              }),
            }}
            pagination={{
              pageSize: 10,
              showTotal: (total) => `Tổng cộng ${total} đề cương`,
              className: "px-4",
            }}
            scroll={{x: 960}}
          />
        )}
      </div>

      <Modal
        title={
          <span className="text-[18px] font-bold text-[#1f2937]">
            Xác nhận Phê duyệt Đề cương
          </span>
        }
        open={approveModalOpen}
        onCancel={() => {
          setApproveModalOpen(false);
          setSelectedSyllabus(null);
        }}
        footer={
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              onClick={() => setApproveModalOpen(false)}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              loading={actionLoading}
              disabled={!leaderSignature}
              style={{
                backgroundColor: leaderSignature ? "#16a34a" : undefined,
                borderColor: leaderSignature ? "#16a34a" : undefined,
              }}
              onClick={handleConfirmApprove}
              className="h-9 px-4 rounded-[8px] font-semibold"
            >
              Ký duyệt &amp; Ban hành
            </Button>
          </div>
        }
      >
        {selectedSyllabus && (
          <div className="py-2 flex flex-col gap-3">
            <div className="text-[13px] text-[#374151]">
              Đề cương:{" "}
              <strong className="text-[#1f2937]">
                {selectedSyllabus.name || selectedSyllabus.subject?.name}
              </strong>
            </div>
            <div className="text-[13px] text-[#374151]">
              Giảng viên biên soạn:{" "}
              <strong className="text-[#1f2937]">
                {selectedSyllabus.lecturer?.last_name}{" "}
                {selectedSyllabus.lecturer?.first_name}
              </strong>
            </div>

            <div className="p-4 border border-dashed border-[#cbd5e1] rounded-[10px] bg-[#f8fafc] text-center">
              <div className="text-[12px] font-semibold text-[#6b7280] uppercase mb-2">
                Chữ ký số Lãnh đạo Khoa
              </div>
              {leaderSignature ? (
                <img
                  src={resolveMediaUrl(leaderSignature)}
                  alt="Chữ ký Lãnh đạo"
                  className="max-h-[70px] mx-auto object-contain"
                />
              ) : (
                <div className="text-[12px] text-[#dc2626]">
                  Bạn chưa thiết lập chữ ký cá nhân trong Hồ sơ. Hãy vào trang
                  Hồ sơ để vẽ hoặc tải lên chữ ký.
                </div>
              )}
            </div>

            <WarningAlert
              message="Lưu ý"
              description="Sau khi phê duyệt, đề cương sẽ được đóng dấu xác nhận và cho phép xuất tệp Word chính thức kèm chữ ký số của Lãnh đạo khoa."
            />

            <div>
              <Button
                icon={<EyeOutlined />}
                onClick={handlePreviewBeforeApprove}
                className="rounded-[8px] font-medium text-[#1890ff] border-[#91caff]"
              >
                Xem nội dung đề cương
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        title={
          <span className="text-[18px] font-bold text-[#1f2937]">
            {`Ký duyệt hàng loạt (${batchTargets.length} đề cương)`}
          </span>
        }
        open={batchModalOpen}
        onCancel={() => setBatchModalOpen(false)}
        footer={
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              onClick={() => setBatchModalOpen(false)}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              loading={actionLoading}
              disabled={!leaderSignature || batchTargets.length === 0}
              style={{
                backgroundColor: leaderSignature ? "#16a34a" : undefined,
                borderColor: leaderSignature ? "#16a34a" : undefined,
              }}
              onClick={handleConfirmBatchApprove}
              className="h-9 px-4 rounded-[8px] font-semibold"
            >
              {`Xác nhận ký duyệt (${batchTargets.length})`}
            </Button>
          </div>
        }
      >
        <div className="py-2 flex flex-col gap-3">
          <div className="text-[13px] text-[#4b5563]">
            Danh sách đề cương sẽ được phê duyệt và chèn chữ ký điện tử của bạn:
          </div>
          <div className="max-h-[180px] overflow-y-auto border border-[#e2e8f0] rounded-[8px] divide-y divide-[#e2e8f0]">
            {batchTargets.map((item) => (
              <div
                key={item.id}
                className="px-3 py-2 text-[13px] flex items-center justify-between gap-2"
              >
                <span className="font-semibold text-[#1890ff] shrink-0">
                  {item.subject?.code || `#${item.id}`}
                </span>
                <span className="text-[#1f2937] font-medium truncate flex-1">
                  {item.name || item.subject?.name}
                </span>
              </div>
            ))}
          </div>

          <div className="p-4 border border-dashed border-[#cbd5e1] rounded-[10px] bg-[#f8fafc] text-center">
            <div className="text-[12px] font-semibold text-[#6b7280] uppercase mb-2">
              Chữ ký số Lãnh đạo Khoa
            </div>
            {leaderSignature ? (
              <img
                src={resolveMediaUrl(leaderSignature)}
                alt="Chữ ký Lãnh đạo"
                className="max-h-[70px] mx-auto object-contain"
              />
            ) : (
              <div className="text-[12px] text-[#dc2626]">
                Bạn chưa thiết lập chữ ký cá nhân trong Hồ sơ. Hãy vào trang Hồ
                sơ để vẽ hoặc tải lên chữ ký.
              </div>
            )}
          </div>
        </div>
      </Modal>

      <Modal
        title={
          <span className="text-[18px] font-bold text-[#1f2937]">
            Yêu cầu chỉnh sửa đề cương
          </span>
        }
        open={unapproveModal.open}
        onCancel={() =>
          setUnapproveModal({
            open: false,
            record: null,
            reason: "",
            loading: false,
          })
        }
        footer={
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              onClick={() =>
                setUnapproveModal({
                  open: false,
                  record: null,
                  reason: "",
                  loading: false,
                })
              }
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              danger
              loading={unapproveModal.loading}
              onClick={handleConfirmUnapprove}
              className="h-9 px-4 rounded-[8px] font-semibold"
            >
              Gửi yêu cầu sửa
            </Button>
          </div>
        }
      >
        <div className="py-2 flex flex-col gap-3">
          <div className="text-[13px] text-[#374151]">
            Bạn đang yêu cầu giảng viên chỉnh sửa lại đề cương:{" "}
            <strong className="text-[#1f2937]">
              {unapproveModal.record?.name}
            </strong>
            .
          </div>
          <div className="text-[13px] text-[#6b7280]">
            Vui lòng nhập lý do hoặc các điểm cần sửa đổi để giảng viên nắm rõ:
          </div>
          <Input.TextArea
            rows={4}
            placeholder="Ví dụ: Cần cập nhật lại chuẩn đầu ra học phần (CLO 2.1) và bổ sung giáo trình mới..."
            value={unapproveModal.reason}
            onChange={(e) =>
              setUnapproveModal((prev) => ({...prev, reason: e.target.value}))
            }
            className="rounded-[8px]"
          />
        </div>
      </Modal>
    </div>
  );
};

export default FacultyApprovals;
