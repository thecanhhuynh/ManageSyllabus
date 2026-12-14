import {
  message,
  notification,
  Button,
  Tooltip,
  Modal,
  Input,
  Spin,
} from "antd";
import { StatusTag, SuccessAlert, WarningAlert } from "../../components/common";
import {useEffect, useState, useRef, useContext, useTransition} from "react";
import {useParams, useSearchParams} from "react-router-dom";
import {
  CheckCircleOutlined,
  FileWordOutlined,
  ExclamationCircleOutlined,
  SafetyCertificateOutlined,
  SaveOutlined,
} from "@ant-design/icons";
import {authApis, endpoints} from "../../config/Apis";
import cookies from "react-cookies";
import {MyUserContext} from "../../config/contexts/MyContext";
import MySpinner from "../../components/common/LoadingSpinner";
import MainSectionForm from "./MainSectionForm";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import CustomColumnService from "../../services/customColumnService";
import SignatureService from "../../services/signatureService";
import {getApiErrorMessage, getApiSuccessMessage} from "../../utils/apiMessage";
import SignaturePadModal from "../../components/signature/SignaturePadModal";
import {resolveMediaUrl} from "../../utils/mediaUtils";

/**
 * Trang chỉnh sửa chi tiết đề cương môn học, hỗ trợ ký nộp duyệt, phê duyệt, hủy duyệt, xuất DOCX và đồng bộ SSE theo thời gian thực.
 */
const SyllabusEdit = () => {
  const [notifyApi, notifyContextHolder] = notification.useNotification();
  const params = useParams();
  const [searchParams] = useSearchParams();
  const syllabusId = params.syllabusId;
  const [loading, setLoading] = useState(true);
  const [syllabusData, setSyllabusData] = useState({});
  const [selectedSectionId, setSelectedSectionId] = useState(null);
  const [activeSectionId, setActiveSectionId] = useState(null);
  const [isSwitchingTab, startTabTransition] = useTransition();
  const [isSectionSaving, setIsSectionSaving] = useState(false);
  const activeFormRef = useRef(null);

  const handleSelectSection = (secId) => {
    if (secId === selectedSectionId) return;
    setSelectedSectionId(secId);
    window.scrollTo({top: 0, behavior: "smooth"});
    startTabTransition(() => {
      setActiveSectionId(secId);
    });
  };
  const [approving, setApproving] = useState(false);
  const [unapproving, setUnapproving] = useState(false);
  const [signing, setSigning] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [approveModalOpen, setApproveModalOpen] = useState(false);
  const [unapproveModalOpen, setUnapproveModalOpen] = useState(false);
  const [signModalOpen, setSignModalOpen] = useState(false);
  const [checkingValidation, setCheckingValidation] = useState(false);
  const [validationModal, setValidationModal] = useState({open: false, items: []});
  const [unapproveReason, setUnapproveReason] = useState("");
  const [leaderSignature, setLeaderSignature] = useState(null);
  const [user] = useContext(MyUserContext);
  const templateIdRef = useRef(null);

  const isFacultyLeader =
    user?.lecturer?.is_leader ||
    user?.is_superuser ||
    user?.user_role === "admin";
  const isAdmin = user?.is_superuser || user?.user_role === "admin";
  const isSelfAuthored = Boolean(
    (syllabusData?.lecturer?.id &&
      user?.lecturer?.id &&
      syllabusData.lecturer.id === user.lecturer.id) ||
    (syllabusData?.lecturer?.user?.id &&
      user?.id &&
      syllabusData.lecturer.user.id === user.id) ||
    (syllabusData?.lecturer_id &&
      (syllabusData.lecturer_id === user?.lecturer?.id ||
        syllabusData.lecturer_id === user?.id)),
  );
  const isApproved = Boolean(
    (syllabusData?.is_approved || syllabusData?.status === "Approved") &&
    syllabusData?.approved_by,
  );
  const isSubmitted = syllabusData?.status === "Submitted";
  const isApproverPreview =
    searchParams.get("preview") === "1" ||
    Boolean(isFacultyLeader && !isSelfAuthored && !isAdmin);
  const isReadOnly = isApproved || isSubmitted || isApproverPreview;
  const canSignAndSubmit =
    (isSelfAuthored || isAdmin) &&
    !isApproved &&
    !isSubmitted &&
    !isApproverPreview;

  /**
   * Kiểm tra điều kiện hoàn thiện nội dung đề cương trước khi mở modal ký xác nhận và nộp duyệt.
   */
  const handleStartSignAndSubmit = async () => {
    try {
      setCheckingValidation(true);
      const status = await SignatureService.checkValidationStatus(syllabusId);
      if (!status?.is_complete) {
        setValidationModal({
          open: true,
          items: status?.missing_items || ["Đề cương chưa điền đầy đủ nội dung."],
        });
        return;
      }
      setSignModalOpen(true);
    } catch (err) {
      console.error("Lỗi kiểm tra ràng buộc đề cương:", err);
      setSignModalOpen(true);
    } finally {
      setCheckingValidation(false);
    }
  };

  /**
   * Gửi ảnh chữ ký của giảng viên để ký xác nhận và chuyển đề cương sang trạng thái chờ duyệt.
   * @param {string} sigData - Dữ liệu ảnh chữ ký (base64 hoặc URL).
   */
  const handleConfirmSignAndSubmit = async (sigData) => {
    try {
      setSigning(true);
      const res = await SignatureService.signSyllabus(syllabusId, {
        role: "lecturer",
        signature_image: sigData,
      });
      message.success(
        getApiSuccessMessage(res, "Ký xác nhận và nộp duyệt đề cương thành công!"),
      );
      setSignModalOpen(false);
      await loadSyllabusDetail(syllabusId);
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi ký và nộp duyệt đề cương!"));
    } finally {
      setSigning(false);
    }
  };

  const handleOpenApproveModal = async () => {
    setApproveModalOpen(true);
    try {
      const data = await SignatureService.getUserSignature();
      setLeaderSignature(data?.signature_url || null);
    } catch (err) {
      console.error("Lỗi lấy chữ ký lãnh đạo:", err);
    }
  };

  /**
   * Phê duyệt chính thức đề cương và tải lại dữ liệu chi tiết.
   */
  const handleApproveSyllabus = async () => {
    try {
      setApproving(true);
      const res = await SignatureService.approveSyllabus(syllabusId);
      message.success(
        getApiSuccessMessage(res, "Phê duyệt đề cương thành công!"),
      );
      setApproveModalOpen(false);
      await loadSyllabusDetail(syllabusId);
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi phê duyệt đề cương!"));
    } finally {
      setApproving(false);
    }
  };

  /**
   * Hủy phê duyệt đề cương kèm lý do yêu cầu chỉnh sửa và chuyển về trạng thái Bản nháp.
   */
  const handleConfirmUnapproveSyllabus = async () => {
    if (!unapproveReason.trim()) {
      message.warning("Vui lòng nhập lý do hoặc các điểm cần chỉnh sửa!");
      return;
    }
    try {
      setUnapproving(true);
      const res = await SignatureService.unapproveSyllabus(
        syllabusId,
        unapproveReason.trim(),
      );
      message.success(
        getApiSuccessMessage(
          res,
          "Đã hủy phê duyệt, đề cương đã chuyển về Bản nháp để chỉnh sửa.",
        ),
      );
      setUnapproveModalOpen(false);
      setUnapproveReason("");
      await loadSyllabusDetail(syllabusId);
    } catch (err) {
      console.error(err);
      message.error(getApiErrorMessage(err, "Lỗi khi hủy phê duyệt đề cương!"));
    } finally {
      setUnapproving(false);
    }
  };

  /**
   * Tải xuống tệp Word (.docx) chính thức của đề cương đã được phê duyệt.
   */
  const handleExportDocx = async () => {
    if (!isApproved) {
      message.warning(
        "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất file chính thức.",
      );
      return;
    }
    try {
      setExporting(true);
      message.loading({
        content: "Đang tạo file Word...",
        key: `export_${syllabusId}`,
      });
      const url = endpoints["export-docx"](syllabusId);
      const res = await authApis().get(url, {responseType: "blob"});
      const fileData = res.data ? res.data : res;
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
        content: "Đã tải file Word thành công!",
        key: `export_${syllabusId}`,
      });
    } catch (err) {
      console.error(err);
      message.error({
        content: "Lỗi khi xuất file docx!",
        key: `export_${syllabusId}`,
      });
    } finally {
      setExporting(false);
    }
  };

  /**
   * Tải danh sách cột tùy biến của mẫu và các giá trị tương ứng của đề cương hiện tại vào store.
   * @param {number|object} templateIdInput - ID mẫu đề cương hoặc đối tượng chứa trường id.
   */
  const loadCustomData = async (templateIdInput) => {
    const targetTemplateId =
      typeof templateIdInput === "object"
        ? templateIdInput?.id
        : templateIdInput;
    if (!targetTemplateId) return;
    try {
      const [cols, vals] = await Promise.all([
        CustomColumnService.getCustomColumns(targetTemplateId),
        CustomColumnService.getCustomValues(syllabusId),
      ]);
      const valMap = {};
      (vals || []).forEach((v) => {
        const colId = v.column || v.column_id;
        if (!colId) return;
        valMap[colId] = v.value;
        if (v.object_id) {
          valMap[`${colId}_${v.object_id}`] = v.value;
        }
      });
      useSyllabusStore.getState().setCustomColumns(cols || []);
      useSyllabusStore.getState().setCustomValues(valMap);
    } catch {
      // Ignore if not configured
    }
  };

  /**
   * Tải chi tiết đề cương từ máy chủ và khởi tạo hoặc hợp nhất dữ liệu vào store cục bộ.
   * @param {string|number} id - ID của đề cương.
   * @param {boolean} [isSync=false] - True nếu đang đồng bộ lại cấu trúc mẫu mà vẫn giữ dữ liệu đang soạn.
   */
  const loadSyllabusDetail = async (id, isSync = false) => {
    try {
      setLoading(true);
      const res = await authApis().get(endpoints["syllabus-detail"](id));
      if (res.status === 200) {
        const store = useSyllabusStore.getState();
        const serverRevision = res.data.revision || 1;
        const isCurrentSyllabus = Number(store.currentSyllabus?.id) === Number(res.data.id);
        if (isSync && isCurrentSyllabus) {
          store.mergeTemplateSync(serverRevision, res.data.main_sections);
        } else {
          store.initData(serverRevision, res.data.main_sections);
        }
        store.setLabelOverrides(res.data.label_overrides || {});
        store.setTeachingActivityTypes(res.data.teaching_activity_types || []);
        store.setCurrentSyllabus(res.data);
        setSyllabusData(res.data);
        if (res.data.template) {
          const tplId =
            typeof res.data.template === "object"
              ? res.data.template.id
              : res.data.template;
          templateIdRef.current = tplId;
          loadCustomData(tplId);
        }
      }
    } catch (error) {
      message.error("Tải thông tin đề cương chi tiết thất bại");
      console.log(error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const BASE_URL = process.env.REACT_APP_BASE_URL;
    const token = cookies.load("token");
    if (!token) return;
    const eventSource = new EventSource(
      `${BASE_URL}${endpoints["sse/sync-stream/"]}?token=${encodeURIComponent(token)}`,
    );
    const SYNC_NOTIFICATION_KEY = "template_sync_completed";

    const handleReloadFromNotification = async () => {
      notifyApi.destroy(SYNC_NOTIFICATION_KEY);
      try {
        await Promise.all([
          loadSyllabusDetail(syllabusId, true),
          useSyllabusStore.getState().fetchSelectionDictionary(true),
        ]);
        message.success("Đã làm mới dữ liệu đề cương thành công!");
      } catch (err) {
        console.error("Lỗi khi tải lại dữ liệu:", err);
      }
    };

    eventSource.onmessage = (event) => {
      if (!event?.data) return;
      const data = JSON.parse(event.data);

      if (data.action === "sync_completed") {
        const currentTplId = templateIdRef.current;
        if (
          currentTplId &&
          data.template_id &&
          Number(currentTplId) !== Number(data.template_id)
        ) {
          return;
        }

        notifyApi.info({
          key: SYNC_NOTIFICATION_KEY,
          message: "Template đã được cập nhật",
          description:
            "Chuyên viên vừa thay đổi cấu trúc Template. Vui lòng lưu các dữ liệu đang gõ và làm mới để xem thay đổi.",
          btn: (
            <Button
              type="primary"
              onClick={handleReloadFromNotification}
            >
              Tải lại dữ liệu ngay
            </Button>
          ),
          duration: 0,
        });
        return;
      }

      if (data.action === "style_updated") {
        const currentTplId = templateIdRef.current;
        if (
          currentTplId &&
          data.template_id &&
          Number(currentTplId) !== Number(data.template_id)
        ) {
          return;
        }
        if (data.label_overrides) {
          useSyllabusStore.getState().setLabelOverrides(data.label_overrides);
        }
        const activeTplId = data.template_id || currentTplId;
        if (activeTplId) {
          loadCustomData(activeTplId);
        }
        notifyApi.info({
          message: "Định dạng mẫu đề cương đã được cập nhật",
          description: `Chuyên viên vừa cập nhật mẫu "${data.template_name || ""}". Giao diện đã được tự động làm mới.`,
          duration: 5,
        });
        return;
      }
    };

    return () => {
      notifyApi.destroy(SYNC_NOTIFICATION_KEY);
      eventSource.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [syllabusId]);

  useEffect(() => {
    if (syllabusId) {
      loadSyllabusDetail(syllabusId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [syllabusId]);

  if (loading && !syllabusData.id) {
    return <MySpinner message="Đang tải dữ liệu đề cương..." />;
  }

  const mainSections = syllabusData.main_sections || [];
  const currentSectionIndex = Math.max(
    0,
    mainSections.findIndex((s) => s.id.toString() === String(activeSectionId)),
  );
  const activeMainSection = mainSections[currentSectionIndex] || mainSections[0];

  const renderStatusBadge = () => {
    if (isApproved) {
      return (
        <Tooltip
          title={
            syllabusData.approved_by_name
              ? `Được phê duyệt bởi ${syllabusData.approved_by_name}${syllabusData.approved_date ? ` lúc ${syllabusData.approved_date}` : ""}`
              : "Đề cương đã được phê duyệt"
          }
        >
          <span>
            <StatusTag status="approved" label="Đã phê duyệt" />
          </span>
        </Tooltip>
      );
    }
    if (isSubmitted) {
      return <StatusTag status="pending" label="Chờ phê duyệt" />;
    }
    return <StatusTag status="draft" label="Bản nháp" />;
  };

  return (
    <div className="w-full pb-10">
      {notifyContextHolder}
      <div className="ms-syllabus-layout">
        <aside
          aria-label="Mục lục đề cương"
          className="ms-syllabus-sidebar"
        >
          <div className="px-3.5 pb-2.5 text-[12px] font-bold text-[#9ca3af] uppercase tracking-wider">
            Mục lục đề cương
          </div>
          <nav className="ms-syllabus-sidebar-nav">
            {mainSections.map((section, idx) => {
              const secId = section.id.toString();
              const highlightedId =
                selectedSectionId || activeMainSection?.id.toString();
              const isActive = highlightedId === secId;
              return (
                <button
                  key={secId}
                  type="button"
                  onClick={() => handleSelectSection(secId)}
                  className={`text-left w-full border-0 cursor-pointer px-3.5 py-2.5 rounded-[8px] text-[14px] transition-colors ${
                    isActive
                      ? "bg-[#eff6ff] text-[#1890ff] font-semibold"
                      : "bg-white text-[#1f2937] hover:bg-slate-50 font-normal"
                  }`}
                >
                  {idx + 1}. {section.name}
                </button>
              );
            })}
          </nav>
        </aside>

        <div className="ms-syllabus-content flex-1 min-w-0 flex flex-col gap-[16px]">
          <div className="bg-white border border-[#e2e8f0] rounded-[12px] px-6 py-4 sticky top-[88px] z-30">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex-1 min-w-[260px]">
                <div className="flex items-center flex-wrap gap-3">
                  <h1 className="text-[18px] font-bold text-[#1f2937] m-0 leading-snug">
                    {syllabusData.name || "Chỉnh sửa Đề cương chi tiết"}
                  </h1>
                  {renderStatusBadge()}
                </div>
                <div className="text-[13px] text-[#6b7280] mt-1">
                  Khoa: {syllabusData.faculty_name || "N/A"} · Giảng viên:{" "}
                  {syllabusData.lecturer_name || "N/A"}
                  {isApproved && syllabusData.approved_by_name && (
                    <span>
                      {" "}
                      · Phê duyệt bởi:{" "}
                      <strong className="text-[#16a34a]">
                        {syllabusData.approved_by_name}
                      </strong>
                      {syllabusData.approved_date
                        ? ` (${syllabusData.approved_date})`
                        : ""}
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center flex-wrap gap-2.5">
                {!isApproverPreview && (
                  <Button
                    icon={<FileWordOutlined />}
                    loading={exporting}
                    onClick={handleExportDocx}
                    className="h-9 px-4 rounded-lg font-medium"
                  >
                    Xuất file Word
                  </Button>
                )}

                {!isReadOnly && activeMainSection && (
                  <Button
                    type="primary"
                    ghost
                    icon={<SaveOutlined />}
                    loading={isSectionSaving}
                    onClick={() => activeFormRef.current?.submit()}
                    className="h-9 px-4 rounded-lg font-medium"
                  >
                    Lưu thay đổi
                  </Button>
                )}

                {canSignAndSubmit && (
                  <Tooltip title="Ký xác nhận và nộp đề cương lên Lãnh đạo Khoa phê duyệt">
                    <Button
                      type="primary"
                      icon={<SafetyCertificateOutlined />}
                      style={{
                        background: "#16a34a",
                        borderColor: "#16a34a",
                      }}
                      className="h-9 px-4 rounded-lg font-medium"
                      loading={signing || checkingValidation}
                      onClick={handleStartSignAndSubmit}
                    >
                      Gửi duyệt
                    </Button>
                  </Tooltip>
                )}

                {isFacultyLeader && isSubmitted && !isApproved && (
                  <Tooltip
                    title={
                      isSelfAuthored && !isAdmin
                        ? "Bạn là giảng viên biên soạn đề cương này, không thể tự phê duyệt theo quy định BR-04."
                        : "Ký duyệt & Ban hành"
                    }
                  >
                    <span>
                      <Button
                        type="primary"
                        icon={<CheckCircleOutlined />}
                        disabled={isSelfAuthored && !isAdmin}
                        className="h-9 px-4 rounded-lg font-medium"
                        style={{
                          background:
                            !isSelfAuthored || isAdmin ? "#16a34a" : undefined,
                          borderColor:
                            !isSelfAuthored || isAdmin ? "#16a34a" : undefined,
                        }}
                        loading={approving}
                        onClick={handleOpenApproveModal}
                      >
                        Phê duyệt đề cương
                      </Button>
                    </span>
                  </Tooltip>
                )}

                {isFacultyLeader && isApproved && (
                  <Button
                    danger
                    loading={unapproving}
                    className="h-9 px-4 rounded-lg font-medium"
                    onClick={() => setUnapproveModalOpen(true)}
                  >
                    Yêu cầu chỉnh sửa
                  </Button>
                )}
              </div>
            </div>
          </div>

          {isApproved && (
            <SuccessAlert
              message="Đề cương đã được phê duyệt chính thức"
              description={`Đề cương này đã được phê duyệt bởi ${syllabusData.approved_by_name || "Lãnh đạo Khoa"}${syllabusData.approved_date ? ` lúc ${syllabusData.approved_date}` : ""}. Toàn bộ nội dung hiện đang được khóa ở chế độ chỉ đọc. Nếu cần chỉnh sửa lại, vui lòng liên hệ Lãnh đạo Khoa để hủy duyệt.`}
            />
          )}

          {isSubmitted && !isApproved && (
            <WarningAlert
              message="Đề cương đang chờ Lãnh đạo Khoa phê duyệt"
              description="Đề cương đã được Giảng viên biên soạn ký số và gửi lên Ban Chủ nhiệm Khoa. Trong thời gian chờ phê duyệt, nội dung đề cương được chuyển sang chế độ chỉ đọc để đảm bảo tính toàn vẹn."
            />
          )}

          {activeMainSection && (
            <Spin spinning={isSwitchingTab} description="Đang chuyển mục...">
              <MainSectionForm
                ref={activeFormRef}
                key={activeMainSection.id}
                syllabusId={syllabusId}
                mainSection={activeMainSection}
                sectionIndex={currentSectionIndex}
                isApproved={isReadOnly}
                onSavingChange={setIsSectionSaving}
              />
            </Spin>
          )}
        </div>
      </div>

        <Modal
          title={<span>🛡️ Xác nhận Phê duyệt đề cương đào tạo</span>}
          open={approveModalOpen}
          onCancel={() => setApproveModalOpen(false)}
          onOk={handleApproveSyllabus}
          okText="Xác nhận phê duyệt"
          cancelText="Đóng"
          confirmLoading={approving}
        >
          <div className="py-2" style={{lineHeight: 1.8}}>
            <div style={{marginBottom: 8}}>
              <strong>Tên đề cương:</strong> {syllabusData.name}
            </div>
            <div style={{marginBottom: 8}}>
              <strong>Khoa:</strong> {syllabusData.faculty_name} |{" "}
              <strong>Giảng viên:</strong> {syllabusData.lecturer_name}
            </div>
            <div
              style={{
                padding: 12,
                background: "#f8fafc",
                borderRadius: 8,
                border: "1px solid #e2e8f0",
                fontSize: 13,
                color: "#475569",
                marginBottom: 12,
              }}
            >
              Khi phê duyệt, đề cương sẽ được ban hành chính thức. Chữ ký cá
              nhân của Lãnh đạo Khoa ({user?.last_name} {user?.first_name}) sẽ
              được tự động đóng dấu vào bảng chữ ký ở chân trang khi xuất file
              Word.
            </div>
            {leaderSignature ? (
              <div
                style={{
                  textAlign: "center",
                  padding: 12,
                  border: "1.5px dashed #16a34a",
                  borderRadius: 8,
                  background: "#f0fdf4",
                }}
              >
                <div
                  style={{
                    fontSize: 12,
                    color: "#16a34a",
                    fontWeight: 600,
                    marginBottom: 4,
                  }}
                >
                  Chữ ký cá nhân của bạn sẽ được sử dụng:
                </div>
                <img
                  src={resolveMediaUrl(leaderSignature)}
                  alt="Chữ ký lãnh đạo"
                  style={{
                    maxHeight: 65,
                    maxWidth: "100%",
                    objectFit: "contain",
                  }}
                />
              </div>
            ) : (
              <div
                style={{fontSize: 13, color: "#ea580c", fontStyle: "italic"}}
              >
                ⚠️ Bạn chưa thiết lập chữ ký cá nhân trong trang Thông tin cá
                nhân. Bạn vẫn có thể phê duyệt, nhưng file Word xuất ra sẽ để
                trống phần chữ ký.
              </div>
            )}
          </div>
        </Modal>

        <Modal
          title={
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                color: "#d97706",
              }}
            >
              <ExclamationCircleOutlined />
              <span>Yêu cầu chỉnh sửa đề cương</span>
            </div>
          }
          open={unapproveModalOpen}
          onOk={handleConfirmUnapproveSyllabus}
          onCancel={() => {
            setUnapproveModalOpen(false);
            setUnapproveReason("");
          }}
          okText="Gửi yêu cầu sửa"
          cancelText="Đóng"
          okButtonProps={{danger: true}}
          confirmLoading={unapproving}
        >
          <div style={{display: "flex", flexDirection: "column", gap: 12}}>
            <p style={{margin: 0, color: "#475569"}}>
              Vui lòng nhập lý do hoặc nội dung cần chỉnh sửa để thông báo đến
              giảng viên biên soạn:
            </p>
            <Input.TextArea
              rows={4}
              placeholder="Nhập chi tiết các nội dung cần giảng viên hoàn thiện hoặc chỉnh sửa..."
              value={unapproveReason}
              onChange={(e) => setUnapproveReason(e.target.value)}
              maxLength={500}
              showCount
            />
          </div>
        </Modal>

        <Modal
          title={
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                color: "#dc2626",
                fontWeight: 700,
                fontSize: 16,
              }}
            >
              <ExclamationCircleOutlined />
              <span>Đề cương chưa đủ điều kiện nộp duyệt</span>
            </div>
          }
          open={validationModal.open}
          onOk={() => setValidationModal({open: false, items: []})}
          onCancel={() => setValidationModal({open: false, items: []})}
          okText="Đã hiểu, tôi sẽ hoàn thiện nội dung"
          cancelButtonProps={{style: {display: "none"}}}
          width={580}
        >
          <div style={{display: "flex", flexDirection: "column", gap: 12}}>
            <p style={{margin: 0, color: "#475569", lineHeight: 1.6}}>
              Theo quy định chất lượng đào tạo, tất cả các mục trong đề cương đều
              phải có giá trị và đạt chuẩn trước khi ký nộp lên Lãnh đạo Khoa.
            </p>
            <div style={{fontWeight: 600, color: "#1f2937"}}>
              Các mục hiện tại đang bị thiếu hoặc chưa hoàn thành:
            </div>
            <div
              style={{
                maxHeight: 260,
                overflowY: "auto",
                background: "#fff1f2",
                border: "1px solid #fecdd3",
                borderRadius: 8,
                padding: "10px 16px",
              }}
            >
              <ul style={{margin: 0, paddingLeft: 18, color: "#be123c"}}>
                {validationModal.items.map((item, idx) => (
                  <li key={idx} style={{marginBottom: 4}}>
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Modal>

        <SignaturePadModal
          visible={signModalOpen}
          onCancel={() => setSignModalOpen(false)}
          onConfirm={handleConfirmSignAndSubmit}
          roleTitle="Ký xác nhận & Nộp duyệt đề cương"
          mode="sign"
        />
    </div>
  );
};

export default SyllabusEdit;
