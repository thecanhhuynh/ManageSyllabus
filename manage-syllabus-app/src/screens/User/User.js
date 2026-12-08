import React, { useContext, useEffect, useState, useCallback, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  Avatar,
  Button,
  Form,
  Input,
  message,
  Tag,
  Modal,
  Upload,
  Popconfirm,
  Spin,
  Empty,
} from "antd";
import {
  EditOutlined,
  DeleteOutlined,
  SafetyCertificateOutlined,
  KeyOutlined,
  UploadOutlined,
  LockOutlined,
  CheckOutlined,
} from "@ant-design/icons";
import dayjs from "dayjs";
import SignaturePadModal from "../../components/signature/SignaturePadModal";
import SignatureService from "../../services/signatureService";
import NotificationService from "../../services/notificationService";
import { resolveMediaUrl } from "../../utils/mediaUtils";
import { MyUserContext } from "../../config/contexts/MyContext";
import { authApis, endpoints } from "../../config/Apis";
import MySpinner from "../../components/common/LoadingSpinner";
import LazySelect from "../../components/common/LazySelect";
import CleanInput from "../../components/common/CleanInput";
import { cleanFormData } from "../../utils/stringUtils";

const FACULTY_ROLE_MAP = {
  dean: { label: "Trưởng khoa", color: "volcano" },
  vice_dean: { label: "Phó trưởng khoa", color: "orange" },
  head_of_dept: { label: "Trưởng bộ môn", color: "cyan" },
  lecturer: { label: "Giảng viên", color: "blue" },
};

const getPrimaryRole = (user) => {
  if (user?.is_superuser || user?.user_role === "admin") {
    return { label: "Quản trị viên", color: "error" };
  }
  if (user?.user_role === "specialist") {
    return { label: "Chuyên viên Phòng Đào tạo", color: "purple" };
  }
  const facultyRole = user?.lecturer?.faculty_role;
  if (facultyRole && FACULTY_ROLE_MAP[facultyRole]) {
    return FACULTY_ROLE_MAP[facultyRole];
  }
  return { label: "Giảng viên", color: "blue" };
};

const getDepartmentLabel = (user) => {
  if (user?.lecturer?.faculty?.name) return user.lecturer.faculty.name;
  if (user?.user_role === "specialist") return "Phòng Đào tạo";
  if (user?.is_superuser || user?.user_role === "admin") return "Ban Quản trị hệ thống";
  return "Chưa cập nhật";
};

const formatRelativeTime = (isoDate) => {
  if (!isoDate) return "";
  const diffMin = dayjs().diff(dayjs(isoDate), "minute");
  if (diffMin < 1) return "Vừa xong";
  if (diffMin < 60) return `${diffMin} phút trước`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours} giờ trước`;
  return dayjs(isoDate).format("DD/MM/YYYY HH:mm");
};

const getSyllabusPermissionBadge = (user, canApprove) => {
  if (user?.user_role === "specialist") {
    return (
      <Tag color="purple" className="m-0 font-medium rounded-[6px]">
        Quản lý mẫu đề cương &amp; cấu trúc
      </Tag>
    );
  }
  if (canApprove) {
    return (
      <Tag
        color="success"
        icon={<SafetyCertificateOutlined />}
        className="m-0 font-medium rounded-[6px]"
      >
        Phê duyệt đề cương
      </Tag>
    );
  }
  return (
    <Tag color="default" className="m-0 font-medium rounded-[6px]">
      Biên soạn &amp; gửi duyệt
    </Tag>
  );
};

/**
 * Thẻ thông báo bên phải màn hình Hồ sơ cá nhân theo thiết kế Figma (Screen 06).
 */
const ProfileNotificationsPanel = ({ user }) => {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const fetchingMoreRef = useRef(false);

  const loadFirstPage = useCallback(async () => {
    if (!user) return;
    try {
      setLoading(true);
      const data = await NotificationService.getNotifications(1, 10);
      setItems(Array.isArray(data?.results) ? data.results : []);
      setUnreadCount(Number(data?.unread_count || 0));
      setPage(1);
      setHasMore(Boolean(data?.next));
    } catch {
      // Giữ im lặng nếu tải thông báo lỗi tạm thời
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadFirstPage();
  }, [loadFirstPage]);

  const loadNextPage = async () => {
    if (!hasMore || fetchingMoreRef.current) return;
    fetchingMoreRef.current = true;
    setLoadingMore(true);
    try {
      const nextPage = page + 1;
      const data = await NotificationService.getNotifications(nextPage, 10);
      const incoming = Array.isArray(data?.results) ? data.results : [];
      setItems((prev) => {
        const seen = new Set(prev.map((i) => i.id));
        return [...prev, ...incoming.filter((i) => !seen.has(i.id))];
      });
      setPage(nextPage);
      setHasMore(Boolean(data?.next));
    } catch {
      // ignore
    } finally {
      setLoadingMore(false);
      fetchingMoreRef.current = false;
    }
  };

  const handleScroll = (e) => {
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget;
    if (scrollHeight - scrollTop - clientHeight <= 40) {
      loadNextPage();
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await NotificationService.markAllAsRead();
      setItems((prev) => prev.map((it) => ({ ...it, is_read: true })));
      setUnreadCount(0);
    } catch {
      message.error("Không thể đánh dấu tất cả đã đọc.");
    }
  };

  const handleItemClick = async (item) => {
    if (!item.is_read) {
      try {
        await NotificationService.markAsRead(item.id);
        setItems((prev) =>
          prev.map((it) => (it.id === item.id ? { ...it, is_read: true } : it)),
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
    if (item.syllabus_id) {
      navigate(`/syllabuses/${item.syllabus_id}`);
    }
  };

  return (
    <div className="bg-white border border-[#1890ff] rounded-[12px] overflow-hidden flex flex-col">
      <div className="px-4 py-3 border-b border-[#e2e8f0] flex items-center justify-between gap-2">
        <span className="text-[15px] font-bold text-[#1f2937]">
          {`Thông báo (${unreadCount})`}
        </span>
        <button
          type="button"
          onClick={handleMarkAllRead}
          disabled={unreadCount === 0}
          className={`text-[13px] font-medium flex items-center gap-1 bg-transparent border-0 p-0 ${
            unreadCount > 0
              ? "text-[#1890ff] hover:text-[#096dd9] cursor-pointer"
              : "text-[#9ca3af] cursor-not-allowed"
          }`}
        >
          <CheckOutlined className="text-[11px]" />
          <span>Đọc tất cả</span>
        </button>
      </div>

      <Spin spinning={loading}>
        <div
          onScroll={handleScroll}
          className="max-h-[440px] overflow-y-auto custom-thin-scrollbar divide-y divide-[#e2e8f0]"
        >
          {items.length === 0 && !loading ? (
            <div className="py-10">
              <Empty description="Chưa có thông báo nào" image={Empty.PRESENTED_IMAGE_SIMPLE} />
            </div>
          ) : (
            items.map((item) => (
              <div
                key={item.id}
                role="button"
                tabIndex={0}
                onClick={() => handleItemClick(item)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") handleItemClick(item);
                }}
                className={`px-4 py-3 cursor-pointer transition-colors hover:bg-[#eff6ff] ${
                  item.is_read ? "bg-white" : "bg-[#eff6ff]/65"
                }`}
              >
                <div
                  className={`text-[13px] leading-snug ${
                    item.is_read
                      ? "text-[#4b5563] font-normal"
                      : "text-[#1f2937] font-semibold"
                  }`}
                >
                  {item.message}
                </div>
                <div className="text-[12px] text-[#6b7280] mt-1.5">
                  {formatRelativeTime(item.created_at)}
                </div>
              </div>
            ))
          )}
          {loadingMore && (
            <div className="py-3 text-center">
              <Spin size="small" />
            </div>
          )}
        </div>
      </Spin>

      <div className="px-4 py-2.5 border-t border-[#e2e8f0] bg-[#f8fafc] text-center text-[11px] text-[#9ca3af]">
        {hasMore ? "Cuộn xuống để tải thêm thông báo" : "Đã hiển thị tất cả thông báo"}
      </div>
    </div>
  );
};

/**
 * Trang hồ sơ cá nhân cho phép xem/sửa thông tin tài khoản, đổi ảnh đại diện,
 * đổi mật khẩu, quản lý chữ ký điện tử và xem thông báo theo thiết kế Figma (Screen 06).
 */
const User = () => {
  const [user, dispatch] = useContext(MyUserContext);
  const [submitLoading, setSubmitLoading] = useState(false);
  const [form] = Form.useForm();
  const [signatureUrl, setSignatureUrl] = useState(null);
  const [signatureModalOpen, setSignatureModalOpen] = useState(false);
  const [signatureLoading, setSignatureLoading] = useState(false);
  const [signatureImgError, setSignatureImgError] = useState(false);
  const [passwordModalOpen, setPasswordModalOpen] = useState(false);
  const [passwordLoading, setPasswordLoading] = useState(false);
  const [avatarUploading, setAvatarUploading] = useState(false);
  const [passwordForm] = Form.useForm();

  const canApprove = Boolean(
    user?.lecturer?.is_leader ||
      user?.is_superuser ||
      user?.user_role === "admin",
  );
  const primaryRole = getPrimaryRole(user);
  const departmentLabel = getDepartmentLabel(user);
  const isLecturerAccount = Boolean(user?.lecturer);

  useEffect(() => {
    setSignatureImgError(false);
  }, [signatureUrl]);

  const loadUserSignature = useCallback(async () => {
    try {
      setSignatureLoading(true);
      const data = await SignatureService.getUserSignature();
      setSignatureUrl(data?.signature_url || null);
    } catch (err) {
      console.error("Lỗi tải chữ ký:", err);
    } finally {
      setSignatureLoading(false);
    }
  }, []);

  const handleSaveSignature = async (sigData) => {
    try {
      setSignatureLoading(true);
      const res = await SignatureService.saveUserSignature(sigData);
      if (res?.signature_url) {
        setSignatureUrl(res.signature_url);
        message.success("Cập nhật chữ ký cá nhân thành công!");
      }
    } catch (err) {
      console.error(err);
      message.error("Lỗi khi lưu chữ ký cá nhân!");
    } finally {
      setSignatureLoading(false);
      setSignatureModalOpen(false);
    }
  };

  const handleDeleteSignature = async () => {
    try {
      setSignatureLoading(true);
      await SignatureService.deleteUserSignature();
      setSignatureUrl(null);
      message.success("Đã xóa chữ ký cá nhân.");
    } catch (err) {
      console.error(err);
      message.error("Lỗi khi xóa chữ ký cá nhân!");
    } finally {
      setSignatureLoading(false);
    }
  };

  useEffect(() => {
    if (!user) {
      form.resetFields();
      return;
    }
    form.setFieldsValue({
      first_name: user.first_name,
      last_name: user.last_name,
      email: user.email,
      room: user.lecturer?.room || user.room,
      faculty: user.lecturer?.faculty?.id,
    });
    loadUserSignature();
  }, [user, form, loadUserSignature]);

  const handleChangePassword = async (values) => {
    setPasswordLoading(true);
    try {
      const res = await authApis().post(endpoints["change-password"], {
        old_password: values.old_password,
        new_password: values.new_password,
      });
      message.success(res.data?.message || "Đổi mật khẩu thành công!");
      setPasswordModalOpen(false);
      passwordForm.resetFields();
    } catch (err) {
      const errMsg = err?.response?.data?.error || "Đổi mật khẩu thất bại!";
      message.error(typeof errMsg === "string" ? errMsg : JSON.stringify(errMsg));
    } finally {
      setPasswordLoading(false);
    }
  };

  const handleAvatarUpload = async (file) => {
    const isImage =
      file.type === "image/png" ||
      file.type === "image/jpeg" ||
      file.type === "image/jpg" ||
      file.type === "image/webp";
    if (!isImage) {
      message.error("Vui lòng chọn tệp ảnh hợp lệ (PNG, JPG, WEBP)!");
      return false;
    }
    if (file.size / 1024 / 1024 > 5) {
      message.error("Kích thước ảnh đại diện tối đa là 5MB!");
      return false;
    }
    const formData = new FormData();
    formData.append("avatar", file);
    setAvatarUploading(true);
    try {
      const res = await authApis().patch(endpoints["profile"], formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      if (res.status === 200) {
        message.success("Cập nhật ảnh đại diện thành công!");
        dispatch({ type: "login", payload: res.data });
      }
    } catch (err) {
      console.error(err);
      message.error("Lỗi khi tải lên ảnh đại diện!");
    } finally {
      setAvatarUploading(false);
    }
    return false;
  };

  const onFinish = async (rawValues) => {
    const values = cleanFormData(rawValues);
    setSubmitLoading(true);
    try {
      const res = await authApis().patch(endpoints["profile"], values);
      if (res.status === 200) {
        message.success("Cập nhật thông tin thành công!");
        dispatch({ type: "login", payload: res.data });
      }
    } catch (error) {
      console.error(error);
      message.error("Có lỗi xảy ra khi lưu thông tin!");
    } finally {
      setSubmitLoading(false);
    }
  };

  if (!user) {
    return <MySpinner message="Đang tải thông tin cá nhân..." />;
  }

  return (
    <div className="w-full max-w-[1280px] mx-auto">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* LEFT CARD: Hồ sơ cá nhân & Chữ ký điện tử */}
        <div className="lg:col-span-8 bg-white border border-[#e2e8f0] rounded-[12px] p-6">
          <div className="flex flex-wrap items-center justify-between gap-4 pb-5 mb-5 border-b border-[#e2e8f0]">
            <div className="flex items-center gap-4 min-w-0">
              <div className="relative shrink-0">
                <Avatar
                  size={64}
                  src={resolveMediaUrl(user.avatar)}
                  className="border border-[#e2e8f0] bg-[#1890ff] text-white font-bold text-[22px]"
                >
                  {!user.avatar &&
                    (user.last_name ? user.last_name.charAt(0).toUpperCase() : "U")}
                </Avatar>
                <span className="absolute bottom-0.5 right-0.5 w-3.5 h-3.5 bg-[#16a34a] rounded-full border-2 border-white" />
              </div>

              <div className="min-w-0">
                <h1 className="text-[20px] font-bold text-[#1f2937] m-0 leading-tight">
                  Hồ sơ cá nhân &amp; Chữ ký điện tử
                </h1>
                <div className="flex flex-wrap items-center gap-2 mt-1.5">
                  <span className="text-[12px] text-[#6b7280]">@{user.username}</span>
                  <Tag color={primaryRole.color} className="m-0 font-semibold rounded-[6px]">
                    {primaryRole.label}
                  </Tag>
                  {getSyllabusPermissionBadge(user, canApprove)}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <Upload
                showUploadList={false}
                beforeUpload={handleAvatarUpload}
                accept="image/png,image/jpeg,image/jpg,image/webp"
              >
                <Button
                  icon={<UploadOutlined />}
                  loading={avatarUploading}
                  className="h-9 rounded-[8px] font-medium"
                >
                  Đổi ảnh
                </Button>
              </Upload>
              <Button
                icon={<KeyOutlined />}
                onClick={() => setPasswordModalOpen(true)}
                className="h-9 rounded-[8px] font-medium"
              >
                Đổi mật khẩu
              </Button>
            </div>
          </div>

          <Form
            form={form}
            layout="vertical"
            onFinish={onFinish}
            requiredMark={false}
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Form.Item
                name="last_name"
                label={
                  <span className="text-[13px] font-semibold text-[#1f2937]">
                    Họ và tên đệm
                  </span>
                }
                rules={[{ required: true, message: "Vui lòng nhập họ và tên đệm!" }]}
                className="mb-3"
              >
                <CleanInput
                  className="h-10 rounded-[8px]"
                  placeholder="Nhập họ và tên đệm"
                />
              </Form.Item>

              <Form.Item
                name="first_name"
                label={
                  <span className="text-[13px] font-semibold text-[#1f2937]">
                    Tên
                  </span>
                }
                rules={[{ required: true, message: "Vui lòng nhập tên!" }]}
                className="mb-3"
              >
                <CleanInput
                  className="h-10 rounded-[8px]"
                  placeholder="Nhập tên"
                />
              </Form.Item>
            </div>

            <Form.Item
              name="email"
              label={
                <span className="text-[13px] font-semibold text-[#1f2937]">
                  Email
                </span>
              }
              rules={[
                { required: true, type: "email", message: "Email không hợp lệ!" },
              ]}
              className="mb-3"
            >
              <CleanInput
                className="h-10 rounded-[8px]"
                placeholder="example@ou.edu.vn"
              />
            </Form.Item>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {isLecturerAccount ? (
                <Form.Item
                  name="faculty"
                  label={
                    <span className="text-[13px] font-semibold text-[#1f2937]">
                      Khoa / Đơn vị
                    </span>
                  }
                  className="mb-3"
                >
                  <LazySelect
                    endpoint={endpoints["faculties"]}
                    placeholder="Chọn khoa"
                    size="large"
                    initialOption={
                      user?.lecturer?.faculty
                        ? {
                            value: user.lecturer.faculty.id,
                            label: user.lecturer.faculty.name,
                          }
                        : null
                    }
                  />
                </Form.Item>
              ) : (
                <Form.Item
                  label={
                    <span className="text-[13px] font-semibold text-[#1f2937]">
                      Khoa / Đơn vị
                    </span>
                  }
                  className="mb-3"
                >
                  <Input
                    value={departmentLabel}
                    disabled
                    className="h-10 rounded-[8px]"
                  />
                </Form.Item>
              )}

              <Form.Item
                name="room"
                label={
                  <span className="text-[13px] font-semibold text-[#1f2937]">
                    Phòng làm việc
                  </span>
                }
                className="mb-3"
              >
                <CleanInput
                  className="h-10 rounded-[8px]"
                  placeholder="VD: P.601, Cơ sở 1"
                />
              </Form.Item>
            </div>
          </Form>

          {/* Digital Signature Box matching Figma Screen 06 */}
          <div className="mt-2 bg-[#f8fafc] border border-[#e2e8f0] rounded-[10px] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="min-w-0 flex-1">
              <div className="text-[13px] font-bold text-[#1f2937]">
                Chữ ký điện tử (Chèn tự động vào bảng ký duyệt DOCX)
              </div>
              {signatureUrl ? (
                <div className="text-[12px] font-medium text-[#16a34a] mt-1">
                  Đã lưu chữ ký số PNG trong suốt
                </div>
              ) : (
                <div className="text-[12px] text-[#6b7280] mt-1">
                  Chưa thiết lập chữ ký điện tử cá nhân
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 mt-3">
                <Button
                  icon={<EditOutlined />}
                  loading={signatureLoading}
                  onClick={() => setSignatureModalOpen(true)}
                  className="h-9 px-4 rounded-[8px] font-medium border-[#1890ff] text-[#1890ff]"
                >
                  {signatureUrl
                    ? "Vẽ lại chữ ký (SignaturePad)"
                    : "Thiết lập chữ ký (SignaturePad)"}
                </Button>
                <Button
                  type="primary"
                  onClick={() => form.submit()}
                  loading={submitLoading}
                  className="h-9 px-4 rounded-[8px] font-semibold"
                >
                  Lưu thông tin
                </Button>
                {signatureUrl && (
                  <Popconfirm
                    title="Xóa chữ ký cá nhân"
                    description="Bạn có chắc chắn muốn xóa chữ ký cá nhân này không?"
                    okText="Xóa"
                    cancelText="Hủy"
                    okButtonProps={{ danger: true }}
                    onConfirm={handleDeleteSignature}
                  >
                    <Button
                      danger
                      type="text"
                      icon={<DeleteOutlined />}
                      loading={signatureLoading}
                      className="h-9 rounded-[8px]"
                    >
                      Xóa chữ ký
                    </Button>
                  </Popconfirm>
                )}
              </div>
            </div>

            {signatureUrl && (
              <div className="w-full sm:w-[170px] h-[78px] bg-white border border-dashed border-[#cbd5e1] rounded-[8px] p-2 flex items-center justify-center shrink-0 overflow-hidden">
                {signatureImgError ? (
                  <span className="text-[11px] text-[#9ca3af] text-center">
                    Không tải được ảnh chữ ký
                  </span>
                ) : (
                  <img
                    src={resolveMediaUrl(signatureUrl)}
                    alt="Chữ ký điện tử"
                    onError={() => setSignatureImgError(true)}
                    className="max-h-full max-w-full object-contain"
                  />
                )}
              </div>
            )}
          </div>

          {/* Account metadata strip */}
          <div className="mt-4 pt-3 border-t border-[#e2e8f0] flex flex-wrap items-center gap-x-5 gap-y-1 text-[12px] text-[#6b7280]">
            <span>
              Ngày tham gia:{" "}
              <strong className="text-[#374151] font-medium">
                {user.date_joined ? dayjs(user.date_joined).format("DD/MM/YYYY") : "—"}
              </strong>
            </span>
            <span>•</span>
            <span>
              Đăng nhập lần cuối:{" "}
              <strong className="text-[#374151] font-medium">
                {user.last_login ? dayjs(user.last_login).format("DD/MM/YYYY HH:mm") : "—"}
              </strong>
            </span>
          </div>
        </div>

        {/* RIGHT CARD: Thông báo */}
        <div className="lg:col-span-4">
          <ProfileNotificationsPanel user={user} />
        </div>
      </div>

      <SignaturePadModal
        visible={signatureModalOpen}
        onCancel={() => setSignatureModalOpen(false)}
        onConfirm={handleSaveSignature}
        mode="profile"
        roleTitle="Cập nhật chữ ký cá nhân"
      />

      <Modal
        title={
          <span className="text-[18px] font-bold text-[#1f2937]">
            Đổi mật khẩu
          </span>
        }
        open={passwordModalOpen}
        onCancel={() => {
          setPasswordModalOpen(false);
          passwordForm.resetFields();
        }}
        destroyOnClose
        footer={
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              onClick={() => {
                setPasswordModalOpen(false);
                passwordForm.resetFields();
              }}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Đóng
            </Button>
            <Button
              type="primary"
              loading={passwordLoading}
              onClick={() => passwordForm.submit()}
              className="h-9 px-4 rounded-[8px] font-medium"
            >
              Cập nhật mật khẩu
            </Button>
          </div>
        }
      >
        <Form
          form={passwordForm}
          layout="vertical"
          onFinish={handleChangePassword}
          className="mt-4"
        >
          <Form.Item
            name="old_password"
            label={<span className="text-[13px] font-semibold text-[#1f2937]">Mật khẩu hiện tại</span>}
            rules={[{ required: true, message: "Vui lòng nhập mật khẩu hiện tại" }]}
          >
            <Input.Password
              prefix={<LockOutlined className="text-[#9ca3af]" />}
              placeholder="Nhập mật khẩu cũ"
              className="h-10 rounded-[8px]"
            />
          </Form.Item>

          <Form.Item
            name="new_password"
            label={<span className="text-[13px] font-semibold text-[#1f2937]">Mật khẩu mới</span>}
            rules={[
              { required: true, message: "Vui lòng nhập mật khẩu mới" },
              { min: 8, message: "Mật khẩu mới phải có tối thiểu 8 ký tự" },
              {
                pattern: /(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/,
                message: "Mật khẩu phải chứa ít nhất một chữ hoa, một chữ thường và một chữ số",
              },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (value && getFieldValue("old_password") === value) {
                    return Promise.reject(new Error("Mật khẩu mới không được trùng với mật khẩu cũ!"));
                  }
                  return Promise.resolve();
                },
              }),
            ]}
          >
            <Input.Password
              prefix={<LockOutlined className="text-[#9ca3af]" />}
              placeholder="Tối thiểu 8 ký tự, có chữ hoa, thường & số"
              className="h-10 rounded-[8px]"
            />
          </Form.Item>

          <Form.Item
            name="confirm_password"
            label={<span className="text-[13px] font-semibold text-[#1f2937]">Xác nhận mật khẩu mới</span>}
            dependencies={["new_password"]}
            rules={[
              { required: true, message: "Vui lòng xác nhận lại mật khẩu mới" },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue("new_password") === value) {
                    return Promise.resolve();
                  }
                  return Promise.reject(new Error("Mật khẩu xác nhận không khớp!"));
                },
              }),
            ]}
          >
            <Input.Password
              prefix={<LockOutlined className="text-[#9ca3af]" />}
              placeholder="Nhập lại mật khẩu mới"
              className="h-10 rounded-[8px]"
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default User;
