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
import {useEffect, useState} from "react";
import {authApis, endpoints} from "../../config/Apis";
import {
  SearchOutlined,
  EditOutlined,
  EyeOutlined,
  FileWordOutlined,
  FilePdfOutlined,
  CheckCircleOutlined,
  SafetyCertificateOutlined,
  SettingOutlined,
  FileTextOutlined,
  UserOutlined,
} from "@ant-design/icons";
import MySpinner from "../../components/common/LoadingSpinner";
import LazySelect from "../../components/common/LazySelect";
import StatusTag from "../../components/common/StatusTag";
import DashboardHeader from "../../components/common/DashboardHeader";
import {useNavigate, useSearchParams} from "react-router-dom";
import {useAuth} from "../../config/contexts/MyContext";
import SignatureService from "../../services/signatureService";
import {getApiErrorMessage, getApiSuccessMessage} from "../../utils/apiMessage";
import {exportSyllabusFile} from "../../utils/exportFileHelper";
import CleanInput from "../../components/common/CleanInput";

const buildHomeQuickStats = (programs, activeTab, tabCache) => {
  if (!programs || programs.length === 0) return [];
  const stats = [`${programs.length} chương trình đào tạo`];
  const activeProgram = programs.find((p) => String(p.id) === String(activeTab));
  const activeCache = activeTab ? tabCache[String(activeTab)] : null;
  if (activeProgram && typeof activeCache?.total === "number") {
    stats.push(`${activeCache.total} đề cương (${activeProgram.name})`);
  }
  return stats;
};

const resolveHomePrimaryAction = (auth, nav) => {
  if (auth.isAdmin) {
    return {
      label: "Quản trị hệ thống",
      icon: <SettingOutlined />,
      onClick: () => nav("/admin"),
    };
  }
  if (auth.isSpecialist) {
    return {
      label: "Thiết kế biểu mẫu",
      icon: <FileTextOutlined />,
      onClick: () => nav("/specialist"),
    };
  }
  if (auth.isFacultyLeader) {
    return {
      label: "Phê duyệt đề cương",
      icon: <SafetyCertificateOutlined />,
      onClick: () => nav("/approvals"),
    };
  }
  return {
    label: "Hồ sơ & Chữ ký",
    icon: <UserOutlined />,
    onClick: () => nav("/profile"),
  };
};

const Home = () => {
  const auth = useAuth();
  const {user} = auth;
  const [exportingKey, setExportingKey] = useState(null);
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
  const [searchParams, setSearchParams] = useSearchParams();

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
          const requestedTab = searchParams.get("tab");
          const hasRequestedTab =
            requestedTab &&
            newPrograms.some((p) => String(p.id) === String(requestedTab));
          setActiveTab(
            hasRequestedTab ? String(requestedTab) : newPrograms[0].id.toString(),
          );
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

  useEffect(() => {
    const approveId = searchParams.get("approveId");
    if (!approveId || !user) return;

    const cachedLists = Object.values(tabCache);
    if (cachedLists.length === 0) return;

    const findInCache = () => {
      for (const entry of cachedLists) {
        const hit = (entry?.items || []).find(
          (item) => String(item.id) === String(approveId),
        );
        if (hit) return hit;
      }
      return null;
    };

    const clearApproveParam = () => {
      const next = new URLSearchParams(searchParams);
      next.delete("approveId");
      setSearchParams(next, {replace: true});
    };

    const found = findInCache();
    if (found) {
      setQuickApproveModal({open: true, item: found, loading: false});
      clearApproveParam();
      return;
    }

    const stillLoading = cachedLists.some((entry) => entry?.loading);
    if (stillLoading) return;

    authApis()
      .get(endpoints["syllabus-detail"](approveId))
      .then((res) => {
        if (res?.data?.id) {
          setQuickApproveModal({open: true, item: res.data, loading: false});
        }
      })
      .catch(() => {})
      .finally(clearApproveParam);
  }, [searchParams, setSearchParams, tabCache, user]);

  const handlePreviewBeforeQuickApprove = () => {
    const item = quickApproveModal.item;
    if (!item?.id) return;
    const backParams = new URLSearchParams();
    backParams.set("approveId", String(item.id));
    if (activeTab) backParams.set("tab", String(activeTab));
    const returnUrl = `/?${backParams.toString()}`;
    window.history.replaceState(window.history.state, "", returnUrl);
    nav(
      `/syllabuses/${item.id}?preview=1&returnUrl=${encodeURIComponent(returnUrl)}`,
    );
  };

  const handleTabChange = (key) => {
    setActiveTab(key);
    if (!tabCache[key]) {
      loadSyllabuses(key, 1);
    }
  };

  const handleExportFile = async (itemOrId, fileType = "docx") => {
    const syllabusId = typeof itemOrId === "object" ? itemOrId.id : itemOrId;
    const isApproved =
      typeof itemOrId === "object"
        ? Boolean(
            (itemOrId.is_approved || itemOrId.status === "Approved") &&
            itemOrId.approved_by,
          )
        : true;

    if (typeof itemOrId === "object" && !isApproved) {
      message.warning(
        "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất tệp chính thức.",
      );
      return;
    }

    const activeKey = `${syllabusId}_${fileType}`;
    await exportSyllabusFile({
      syllabusId,
      fileType,
      onStart: () => setExportingKey(activeKey),
      onFinish: () => setExportingKey(null),
    });
  };

  const isFacultyLeader = Boolean(
    user?.lecturer?.is_leader ||
    user?.is_superuser ||
    user?.user_role === "admin",
  );

  const handleQuickApprove = (item) => {
    setQuickApproveModal({open: true, item, loading: false});
  };

  const handleConfirmQuickApprove = async () => {
    const item = quickApproveModal.item;
    if (!item) return;
    try {
      setQuickApproveModal((prev) => ({...prev, loading: true}));
      const res = await SignatureService.approveSyllabus(item.id);
      message.success(
        getApiSuccessMessage(
          res,
          `Đã phê duyệt thành công đề cương "${item.name}"!`,
        ),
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

  const canExportItem = (item) => {
    if (!user || !item) return false;
    if (user.is_superuser || user.user_role === "admin") return true;
    const isOwner = Boolean(
      (item.lecturer?.user?.id && item.lecturer.user.id === user.id) ||
      (item.lecturer?.id &&
        user.lecturer?.id &&
        item.lecturer.id === user.lecturer.id) ||
      (item.lecturer_id &&
        (item.lecturer_id === user.lecturer?.id ||
          item.lecturer_id === user.id)),
    );
    if (isOwner) return true;
    const userFacultyId =
      user.lecturer?.faculty?.id ??
      user.lecturer?.faculty_id ??
      user.lecturer?.faculty;
    const itemFacultyId = item.faculty?.id ?? item.faculty_id ?? item.faculty;
    return Boolean(
      user.lecturer?.is_leader &&
      userFacultyId &&
      itemFacultyId &&
      userFacultyId === itemFacultyId,
    );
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
            {code || "Chưa có"}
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
            : "Chưa phân công");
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
      width: 340,
      fixed: "right",
      render: (_, item) => {
        const canApprove = canApproveItem(item);
        const canExport = canExportItem(item);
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
            {canExport && (
              <>
                <Tooltip
                  title={
                    isApproved
                      ? "Tải xuống tệp Word"
                      : "Đề cương chưa được phê duyệt"
                  }
                >
                  <span>
                    <Button
                      size="small"
                      icon={<FileWordOutlined />}
                      disabled={!isApproved}
                      loading={exportingKey === `${item.id}_docx`}
                      className="rounded-[6px] font-medium"
                      style={
                        isApproved
                          ? {color: "#16a34a", borderColor: "#16a34a"}
                          : undefined
                      }
                      onClick={() => handleExportFile(item, "docx")}
                    >
                      Word
                    </Button>
                  </span>
                </Tooltip>
                <Tooltip
                  title={
                    isApproved
                      ? "Tải xuống tệp PDF"
                      : "Đề cương chưa được phê duyệt"
                  }
                >
                  <span>
                    <Button
                      size="small"
                      icon={<FilePdfOutlined />}
                      disabled={!isApproved}
                      loading={exportingKey === `${item.id}_pdf`}
                      className="rounded-[6px] font-medium"
                      style={
                        isApproved
                          ? {color: "#dc2626", borderColor: "#dc2626"}
                          : undefined
                      }
                      onClick={() => handleExportFile(item, "pdf")}
                    >
                      PDF
                    </Button>
                  </span>
                </Tooltip>
              </>
            )}
          </Space>
        );
      },
    },
  ];

  if (!user) return null;

  return (
    <div className="w-full pb-8">
      <DashboardHeader
        className="mb-[20px]"
        stats={buildHomeQuickStats(programs, activeTab, tabCache)}
        primaryAction={resolveHomePrimaryAction(auth, nav)}
      />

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
          {quickApproveModal.item?.id && (
            <div style={{marginTop: 8}}>
              <Button
                icon={<EyeOutlined />}
                onClick={handlePreviewBeforeQuickApprove}
                className="rounded-[8px] font-medium text-[#1890ff] border-[#91caff]"
              >
                Xem trước nội dung đề cương trước khi duyệt
              </Button>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
};

export default Home;
