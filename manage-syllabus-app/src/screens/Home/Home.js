import {
  Button,
  message,
  Select,
  Space,
  Tooltip,
  Tabs,
  Modal,
  Table,
} from "antd";
import {useContext, useEffect, useState} from "react";
import {authApis, endpoints} from "../../config/Apis";
import {
  SearchOutlined,
  EditOutlined,
  DownloadOutlined,
  CheckCircleOutlined,
} from "@ant-design/icons";
import MySpinner from "../../components/common/LoadingSpinner";
import LazySelect from "../../components/common/LazySelect";
import StatusTag from "../../components/common/StatusTag";
import {useNavigate} from "react-router-dom";
import {MyUserContext} from "../../config/contexts/MyContext";
import SignatureService from "../../services/signatureService";
import {getApiErrorMessage, getApiSuccessMessage} from "../../utils/apiMessage";
import CleanInput from "../../components/common/CleanInput";

/**
 * Trang chủ hiển thị danh sách đề cương theo từng chương trình đào tạo, hỗ trợ tìm kiếm, lọc, phê duyệt nhanh và xuất file Word.
 */
const Home = () => {
  const [user] = useContext(MyUserContext);
  const [exportingId, setExportingId] = useState(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [quickApproveModal, setQuickApproveModal] = useState({
    open: false,
    item: null,
    loading: false,
  });
  const [facultyId, setFacultyId] = useState(null);
  const [subjectId, setSubjectId] = useState(null);
  const [q, setQ] = useState("");

  const [programs, setPrograms] = useState([]);
  const [programPage, setProgramPage] = useState(1);
  const [hasMorePrograms, setHasMorePrograms] = useState(true);
  const [activeTab, setActiveTab] = useState(null);
  const [tabCache, setTabCache] = useState({});

  const nav = useNavigate();

  /**
   * Gọi API tải một trang đề cương của một chương trình đào tạo theo bộ lọc hiện tại.
   * @param {string|number} tabId - ID chương trình đào tạo.
   * @param {number} [pageToLoad=1] - Số trang cần tải.
   */
  const fetchSyllabusesPage = async (tabId, pageToLoad = 1) => {
    let url = `${endpoints["syllabuses-programs"](tabId)}?page=${pageToLoad}`;
    if (q && q.trim()) url += `&q=${encodeURIComponent(q.trim())}`;
    if (facultyId) url += `&faculty=${facultyId}`;
    if (subjectId) url += `&subject=${subjectId}`;

    const res = await authApis().get(url);
    if (res.status !== 200) {
      throw new Error("Tải danh sách đề cương môn học thất bại");
    }
    const newData = res.data.results || res.data || [];
    const total =
      typeof res.data.count === "number" ? res.data.count : newData.length;
    return {
      items: newData,
      total,
      page: pageToLoad,
      hasNext: res.data.next != null,
      loading: false,
    };
  };

  /**
   * Tải danh sách đề cương cho một tab và cập nhật vào tabCache.
   * @param {string|number} tabId - ID chương trình đào tạo đang chọn.
   * @param {number} [pageToLoad=1] - Số trang cần tải.
   */
  const loadSyllabuses = async (tabId, pageToLoad = 1) => {
    const key = tabId.toString();
    setTabCache((prev) => ({
      ...prev,
      [key]: {...prev[key], loading: true},
    }));

    try {
      const cacheEntry = await fetchSyllabusesPage(key, pageToLoad);
      setTabCache((prev) => ({...prev, [key]: cacheEntry}));
    } catch (error) {
      console.error(error);
      message.error("Tải danh sách đề cương môn học thất bại");
      setTabCache((prev) => ({
        ...prev,
        [key]: {
          items: [],
          total: 0,
          page: pageToLoad,
          hasNext: false,
          loading: false,
        },
      }));
    }
  };

  /**
   * Tải trước trang đầu và tổng số lượng đề cương cho toàn bộ danh sách tab CTĐT đang hiển thị.
   * @param {Array<object>} programList - Danh sách chương trình đào tạo cần tải số lượng.
   */
  const prefetchPrograms = async (programList) => {
    if (!programList || programList.length === 0) return;

    setTabCache((prev) => {
      const next = {...prev};
      programList.forEach((prog) => {
        const key = prog.id.toString();
        next[key] = {...next[key], loading: true};
      });
      return next;
    });

    const settledList = await Promise.allSettled(
      programList.map((prog) => fetchSyllabusesPage(prog.id.toString(), 1)),
    );

    setTabCache((prev) => {
      const next = {...prev};
      programList.forEach((prog, idx) => {
        const key = prog.id.toString();
        const settled = settledList[idx];
        if (settled.status === "fulfilled") {
          next[key] = settled.value;
          return;
        }
        next[key] = {
          items: [],
          total: 0,
          page: 1,
          hasNext: false,
          loading: false,
        };
      });
      return next;
    });
  };

  /**
   * Tải danh sách chương trình đào tạo có phân trang và tải trước số lượng đề cương cho tất cả các tab.
   * @param {number} page - Số trang chương trình đào tạo cần tải.
   */
  const loadPrograms = async (page) => {
    try {
      const res = await authApis().get(
        `${endpoints["training-programs"]}?page=${page}`,
      );

      const newPrograms = res.data.results || [];
      setHasMorePrograms(res.data.next != null);
      setProgramPage(page);
      if (page === 1) {
        setPrograms(newPrograms);
        if (newPrograms.length > 0) {
          setActiveTab(newPrograms[0].id.toString());
          prefetchPrograms(newPrograms);
        }
        return;
      }
      setPrograms((prev) => [...prev, ...newPrograms]);
      prefetchPrograms(newPrograms);
    } catch (error) {
      console.error("Lỗi tải chương trình", error);
    }
  };

  useEffect(() => {
    if (!user) return;
    loadPrograms(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const handleTabChange = (key) => {
    setActiveTab(key);
    if (!tabCache[key]) {
      loadSyllabuses(key, 1);
    }
  };

  /**
   * Xuất và tải xuống tệp Word (.docx) chính thức cho đề cương đã được phê duyệt.
   * @param {object|number|string} itemOrId - Đối tượng đề cương hoặc ID của đề cương.
   */
  const handleExportDocx = async (itemOrId) => {
    const syllabusId = typeof itemOrId === "object" ? itemOrId.id : itemOrId;
    const isApproved = typeof itemOrId === "object"
      ? Boolean((itemOrId.is_approved || itemOrId.status === "Approved") && itemOrId.approved_by)
      : true;

    if (typeof itemOrId === "object" && !isApproved) {
      message.warning(
        "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất tệp chính thức.",
      );
      return;
    }

    try {
      setExportingId(syllabusId);
      message.loading({
        content: "Đang tạo tệp Word...",
        key: `export_${syllabusId}`,
      });

      const url = endpoints["export-docx"](syllabusId);
      const res = await authApis().get(url, {responseType: "blob"});

      const fileData = res.data ? res.data : res;
      if (!fileData) {
        throw new Error("Không nhận được dữ liệu tệp từ máy chủ.");
      }

      const blob = new Blob([fileData], {
        type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      });
      const downloadUrl = window.URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = downloadUrl;
      link.setAttribute("download", `De_Cuong_${syllabusId}.docx`);

      document.body.appendChild(link);
      link.click();

      link.parentNode.removeChild(link);
      window.URL.revokeObjectURL(downloadUrl);

      message.success({
        content: "Đã tải tệp Word thành công!",
        key: `export_${syllabusId}`,
      });
    } catch (error) {
      console.error(error);
      if (error?.response?.data instanceof Blob) {
        try {
          const text = await error.response.data.text();
          message.warning({
            content: text || "Đề cương chưa được Lãnh đạo Khoa phê duyệt.",
            key: `export_${syllabusId}`,
          });
          return;
        } catch {
          // fallback
        }
      }
      message.error({
        content: "Lỗi khi xuất tệp Word!",
        key: `export_${syllabusId}`,
      });
    } finally {
      setExportingId(null);
    }
  };

  const isFacultyLeader = Boolean(
    user?.lecturer?.is_leader ||
    user?.is_superuser ||
    user?.user_role === "admin",
  );

  const handleQuickApprove = (item) => {
    setQuickApproveModal({open: true, item, loading: false});
  };

  /**
   * Xác nhận phê duyệt nhanh đề cương đang chọn và tải lại danh sách ở tab hiện tại.
   */
  const handleConfirmQuickApprove = async () => {
    const item = quickApproveModal.item;
    if (!item) return;
    try {
      setQuickApproveModal((prev) => ({...prev, loading: true}));
      const res = await SignatureService.approveSyllabus(item.id);
      message.success(
        getApiSuccessMessage(res, `Đã phê duyệt thành công đề cương "${item.name}"!`),
      );
      setQuickApproveModal({open: false, item: null, loading: false});
      if (activeTab) {
        loadSyllabuses(activeTab, 1);
      }
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi phê duyệt đề cương!"));
      setQuickApproveModal((prev) => ({...prev, loading: false}));
    }
  };

  useEffect(() => {
    if (!user) {
      nav("/login");
    }
  }, [user, nav]);

  useEffect(() => {
    if (programs.length === 0) return undefined;
    const timer = setTimeout(() => {
      prefetchPrograms(programs);
    }, 400);

    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, facultyId, subjectId]);

  /**
   * Kiểm tra người dùng hiện tại có đủ quyền phê duyệt nhanh đề cương đã cho hay không.
   * @param {object} item - Bản ghi đề cương cần kiểm tra.
   * @returns {boolean} True nếu được phép phê duyệt.
   */
  const canApproveItem = (item) => {
    if (!isFacultyLeader) return false;
    if (item.status !== "Submitted" || item.is_approved) return false;
    const isSelfAuthored = Boolean(
      (item.lecturer_id &&
        (item.lecturer_id === user?.lecturer?.id ||
          item.lecturer_id === user?.id)) ||
      (item.lecturer?.id && item.lecturer.id === user?.lecturer?.id) ||
      (item.lecturer?.user?.id && item.lecturer.user.id === user?.id),
    );
    const isAdmin = user?.is_superuser || user?.user_role === "admin";
    if (isSelfAuthored && !isAdmin) return false;
    return true;
  };

  const columns = [
    {
      title: "Mã HP",
      key: "subject_code",
      width: 120,
      render: (_, record) => {
        const code = record.subject_code || record.subject?.code;
        return (
          <span className="text-[#1890ff] font-semibold whitespace-nowrap">
            {code || "N/A"}
          </span>
        );
      },
    },
    {
      title: "Tên Đề cương Môn học",
      key: "name",
      width: 340,
      render: (_, record) => {
        const subjectName = record.subject_name || record.subject?.name;
        const showSubjectSubtitle =
          subjectName && subjectName.trim() !== (record.name || "").trim();
        return (
          <div style={{minWidth: 240, wordBreak: "normal"}}>
            <div
              className="text-[#374151] font-medium"
              onClick={() => nav(`/syllabuses/${record.id}`)}
            >
              {record.name}
            </div>
            {showSubjectSubtitle && (
              <div className="text-[12px] text-[#6b7280] mt-0.5">
                Học phần: {subjectName}
              </div>
            )}
          </div>
        );
      },
    },
    {
      title: "Giảng viên",
      key: "lecturer",
      width: 210,
      render: (_, record) => {
        const lecName =
          record.lecturer_name ||
          (record.lecturer?.last_name
            ? `${record.lecturer.last_name} ${record.lecturer.first_name}`.trim()
            : "N/A");
        return (
          <div style={{minWidth: 150, wordBreak: "normal"}}>
            <div className="text-[#374151] font-medium">{lecName}</div>
            {record.created_date && (
              <div className="text-[12px] text-[#9ca3af] mt-0.5">
                Tạo: {new Date(record.created_date).toLocaleDateString("vi-VN")}
              </div>
            )}
          </div>
        );
      },
    },
    {
      title: "Trạng thái",
      key: "status",
      width: 160,
      render: (_, record) => {
        const isApproved = Boolean(
          record.is_approved || record.status === "Approved",
        );
        if (isApproved) {
          return (
            <Tooltip
              title={
                record.approved_by_name
                  ? `Được duyệt bởi ${record.approved_by_name}${record.approved_date ? ` lúc ${record.approved_date}` : ""}`
                  : "Đề cương đã được phê duyệt"
              }
            >
              <span>
                <StatusTag status="approved" label="Đã phê duyệt" />
              </span>
            </Tooltip>
          );
        }
        if (record.status === "Submitted") {
          return <StatusTag status="pending" label="Chờ phê duyệt" />;
        }
        return <StatusTag status="draft" label="Bản nháp" />;
      },
    },
    {
      title: "Người phê duyệt",
      key: "approver",
      width: 190,
      render: (_, record) => {
        const isApproved = Boolean(
          record.is_approved || record.status === "Approved",
        );
        if (!isApproved) {
          return (
            <span className="text-[#9ca3af] italic text-[13px]">
              Chưa phê duyệt
            </span>
          );
        }
        return (
          <div>
            <div className="text-[#374151] font-medium">
              {record.approved_by_name || "Lãnh đạo Khoa"}
            </div>
            {record.approved_date && (
              <div className="text-[12px] text-[#6b7280]">
                {record.approved_date}
              </div>
            )}
          </div>
        );
      },
    },
    {
      title: "Thao tác",
      key: "actions",
      width: 280,
      fixed: "right",
      render: (_, item) => {
        const canApprove = canApproveItem(item);
        const isApproved = Boolean(
          item.status === "Approved" || item.is_approved,
        );
        return (
          <Space size="small" wrap={false} style={{whiteSpace: "nowrap"}}>
            <Tooltip title="Chỉnh sửa đề cương">
              <Button
                size="small"
                icon={<EditOutlined />}
                type="primary"
                ghost
                className="rounded-[6px] font-medium"
                onClick={() => nav(`/syllabuses/${item.id}`)}
              >
                Chỉnh sửa
              </Button>
            </Tooltip>
            {canApprove && (
              <Tooltip title="Phê duyệt đề cương">
                <Button
                  size="small"
                  type="primary"
                  icon={<CheckCircleOutlined />}
                  className="rounded-[6px] font-medium"
                  style={{backgroundColor: "#16a34a", borderColor: "#16a34a"}}
                  onClick={() => handleQuickApprove(item)}
                >
                  Phê duyệt
                </Button>
              </Tooltip>
            )}
            <Tooltip
              title={
                isApproved
                  ? "Tải xuống file Word"
                  : "Đề cương chưa được phê duyệt"
              }
            >
              <span>
                <Button
                  size="small"
                  icon={<DownloadOutlined />}
                  disabled={!isApproved}
                  loading={exportingId === item.id}
                  className="rounded-[6px] font-medium"
                  style={
                    isApproved
                      ? {color: "#16a34a", borderColor: "#16a34a"}
                      : undefined
                  }
                  onClick={() => handleExportDocx(item)}
                >
                  Xuất file
                </Button>
              </span>
            </Tooltip>
          </Space>
        );
      },
    },
  ];

  if (!user) return null;

  return (
    <div className="w-full pb-8">
      <div className="mb-[20px]">
        <h1 className="text-[22px] font-bold text-[#1f2937] m-0">
          Quản lý Đề cương Môn học
        </h1>
        <p className="text-[13px] text-[#6b7280] mt-1 mb-0">
          Tra cứu, biên soạn, phê duyệt và xuất file DOCX đề cương theo chương trình đào tạo
        </p>
      </div>

      <div className="ms-home-filter-bar flex flex-wrap items-center gap-3 mb-[20px]">
        <div className="flex-1 min-w-[260px]">
          <CleanInput
            placeholder="Tìm kiếm đề cương..."
            prefix={<SearchOutlined className="text-[#9ca3af]" />}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            allowClear
          />
        </div>
        <LazySelect
          endpoint={endpoints["faculties"]}
          placeholder="Chọn Khoa"
          style={{width: 210}}
          allowClear
          value={facultyId}
          onChange={setFacultyId}
        />
        <LazySelect
          endpoint={endpoints["subjects"]}
          placeholder="Chọn môn học"
          style={{width: 220}}
          allowClear
          value={subjectId}
          onChange={setSubjectId}
        />
        <Select
          placeholder="Tất cả trạng thái"
          style={{width: 195}}
          allowClear
          value={statusFilter}
          onChange={(val) => setStatusFilter(val || "all")}
        >
          <Select.Option value="all">Tất cả trạng thái</Select.Option>
          <Select.Option value="Approved">Đã phê duyệt</Select.Option>
          <Select.Option value="Submitted">Chờ phê duyệt</Select.Option>
          <Select.Option value="Draft">Bản nháp</Select.Option>
        </Select>
      </div>

      <div className="ms-home-card bg-white border border-[#e2e8f0] rounded-[12px] overflow-hidden">
        <Tabs
          activeKey={activeTab}
          onChange={handleTabChange}
          type="card"
          tabBarExtraContent={
            hasMorePrograms && (
              <Button type="link" onClick={() => loadPrograms(programPage + 1)}>
                Tải thêm nhóm &rarr;
              </Button>
            )
          }
          items={programs.map((prog) => {
            const currentCache = tabCache[prog.id.toString()] || {};
            const items = currentCache.items || [];
            const isLoading = currentCache.loading;
            const isFirstLoad = isLoading && currentCache.page === 1;
            const tabTotal = currentCache.total;

            const displayItems = items.filter((item) => {
              if (!statusFilter || statusFilter === "all") return true;
              if (statusFilter === "Approved")
                return item.status === "Approved" || item.is_approved;
              if (statusFilter === "Submitted")
                return item.status === "Submitted" && !item.is_approved;
              if (statusFilter === "Draft")
                return (
                  (!item.status || item.status === "Draft") && !item.is_approved
                );
              return true;
            });

            const tabLabel =
              typeof tabTotal === "number"
                ? `${prog.name} - ${prog.academic_year} (${tabTotal})`
                : `${prog.name} - ${prog.academic_year}`;

            return {
              label: tabLabel,
              key: prog.id.toString(),
              children: (
                <div>
                  {isFirstLoad ? (
                    <div className="py-16">
                      <MySpinner />
                    </div>
                  ) : (
                    <Table
                      rowKey="id"
                      loading={isLoading}
                      dataSource={displayItems}
                      columns={columns}
                      pagination={{
                        current: currentCache.page || 1,
                        pageSize: 10,
                        total: currentCache.total || displayItems.length,
                        showTotal: (total, range) =>
                          total > 0
                            ? `Hiển thị ${range[0]}–${range[1]} trong tổng số ${total} đề cương`
                            : "Chưa có đề cương nào",
                        showSizeChanger: false,
                        onChange: (newPage) => loadSyllabuses(prog.id, newPage),
                      }}
                      scroll={{x: 1180}}
                    />
                  )}
                </div>
              ),
            };
          })}
        />
      </div>

      <Modal
        title={<span>🛡️ Xác nhận Phê duyệt nhanh đề cương</span>}
        open={quickApproveModal.open}
        onCancel={() =>
          setQuickApproveModal({open: false, item: null, loading: false})
        }
        onOk={handleConfirmQuickApprove}
        confirmLoading={quickApproveModal.loading}
        okText="Xác nhận duyệt"
        cancelText="Đóng"
      >
        <div style={{lineHeight: 1.8}}>
          <p style={{margin: "0 0 8px 0"}}>
            Bạn có chắc muốn phê duyệt đề cương:{" "}
            <strong>{quickApproveModal.item?.name}</strong>?
          </p>
          <p style={{margin: "0 0 12px 0", color: "#6b7280", fontSize: 13}}>
            Giảng viên biên soạn:{" "}
            <strong>{quickApproveModal.item?.lecturer_name}</strong> | Môn:{" "}
            <strong>{quickApproveModal.item?.subject_name}</strong>
          </p>
          <div
            style={{
              background: "#f0fdf4",
              border: "1px solid #bbf7d0",
              padding: 12,
              borderRadius: 8,
              fontSize: 13,
              color: "#166534",
            }}
          >
            Chữ ký cá nhân trong hồ sơ của bạn ({user?.last_name}{" "}
            {user?.first_name}) sẽ được tự động đóng dấu vào bảng chữ ký ở
            chân trang khi xuất file Word.
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default Home;
