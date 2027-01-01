import React, { useState, useEffect, useRef } from "react";
import { Button, Modal, Popover, Spin, Empty } from "antd";
import { BellOutlined, CheckOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import dayjs from "dayjs";
import {
  NotificationProvider,
  useNotifications,
} from "../../config/contexts/NotificationContext";
import {
  formatNotificationPreview,
  parseUnapproveNotification,
} from "./notificationUtils";

const SCROLL_THRESHOLD_PX = 40;
const SCROLL_DEBOUNCE_MS = 250;

const formatNotificationTime = (isoDate) => {
  if (!isoDate) return "";
  const diffMin = dayjs().diff(dayjs(isoDate), "minute");
  if (diffMin < 1) return "Vừa xong";
  if (diffMin < 60) return `${diffMin} phút trước`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours} giờ trước`;
  return dayjs(isoDate).format("DD/MM/YYYY HH:mm");
};

const NotificationItemRow = ({ item, onClick }) => (
  <div
    role="button"
    tabIndex={0}
    onClick={() => onClick(item)}
    onKeyDown={(e) => {
      if (e.key === "Enter" || e.key === " ") onClick(item);
    }}
    className={`px-3 py-2.5 border-b border-gray-100 cursor-pointer transition-colors hover:bg-blue-50/60 flex items-start gap-2.5 ${
      item.is_read ? "bg-white" : "bg-blue-50/35"
    }`}
  >
    <span
      className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${
        item.is_read ? "bg-transparent" : "bg-blue-600"
      }`}
    />
    <div className="min-w-0 flex-1">
      <div
        className={`text-xs leading-snug break-words ${
          item.is_read ? "text-gray-600" : "text-gray-900 font-medium"
        }`}
      >
        {formatNotificationPreview(item.message)}
      </div>
      <div className="text-[11px] text-gray-400 mt-1">
        {formatNotificationTime(item.created_at)}
      </div>
    </div>
  </div>
);

const UnapproveReasonModal = ({ detail, onClose, onNavigate }) => {
  const hasRedirect = Boolean(detail?.redirectUrl?.startsWith("/"));

  return (
    <Modal
      title="Lí do hủy phê duyệt đề cương"
      open={Boolean(detail)}
      onCancel={onClose}
      footer={
        <div className="flex items-center justify-end gap-2">
          <Button onClick={onClose}>Đóng</Button>
          {hasRedirect && (
            <Button type="primary" onClick={onNavigate}>
              Đi tới đề cương
            </Button>
          )}
        </div>
      }
    >
      {detail && (
        <div className="space-y-3 text-sm text-gray-700">
          <div>
            Đề cương:{" "}
            <strong className="text-gray-900">{detail.syllabusName}</strong>
          </div>
          {detail.createdAt && (
            <div className="text-xs text-gray-400">
              {formatNotificationTime(detail.createdAt)}
            </div>
          )}
          <div>
            <div className="text-xs font-semibold text-gray-500 mb-1">
              Lí do bị hủy phê duyệt:
            </div>
            <div className="p-3 rounded-lg bg-red-50/70 border border-red-200 text-gray-800 whitespace-pre-wrap break-words max-h-[260px] overflow-y-auto leading-relaxed">
              {detail.reason || "Không có lí do cụ thể."}
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
};

const NotificationBellInner = ({ user }) => {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [unapproveDetail, setUnapproveDetail] = useState(null);
  const scrollTimerRef = useRef(null);

  const {
    items,
    unreadCount,
    hasMore,
    loading,
    loadingMore,
    fetchFirstPage,
    fetchNextPage,
    markAsRead,
    markAllAsRead,
  } = useNotifications();

  useEffect(() => {
    return () => {
      if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current);
    };
  }, []);

  const handleScroll = (e) => {
    if (!hasMore || loadingMore) return;
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget;
    if (scrollHeight - scrollTop - clientHeight > SCROLL_THRESHOLD_PX) return;

    if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current);
    scrollTimerRef.current = setTimeout(() => {
      fetchNextPage();
    }, SCROLL_DEBOUNCE_MS);
  };

  const handleItemClick = async (item) => {
    if (!item) return;
    await markAsRead(item);
    setOpen(false);
    const parsedUnapprove = parseUnapproveNotification(item.message);
    if (parsedUnapprove) {
      setUnapproveDetail({
        ...parsedUnapprove,
        createdAt: item.created_at,
        redirectUrl: item.redirect_url,
      });
      return;
    }
    if (item.redirect_url && item.redirect_url.startsWith("/")) {
      navigate(item.redirect_url);
    }
  };

  const handleNavigateFromModal = () => {
    const targetUrl = unapproveDetail?.redirectUrl;
    setUnapproveDetail(null);
    if (targetUrl && targetUrl.startsWith("/")) {
      navigate(targetUrl);
    }
  };

  if (!user) return null;

  const popoverContent = (
    <div className="w-[340px]">
      <div className="flex items-center justify-between px-3 py-2 border-b border-gray-200">
        <span className="font-semibold text-sm text-gray-800">
          Thông báo {unreadCount > 0 ? `(${unreadCount})` : ""}
        </span>
        {unreadCount > 0 && (
          <Button
            type="link"
            size="small"
            icon={<CheckOutlined />}
            className="p-0 h-auto text-xs"
            onClick={markAllAsRead}
          >
            Đọc tất cả
          </Button>
        )}
      </div>

      <div
        data-testid="notification-scroll-list"
        className="max-h-[360px] overflow-y-auto"
        onScroll={handleScroll}
      >
        {loading && items.length === 0 ? (
          <div className="py-8 flex justify-center">
            <Spin size="small" />
          </div>
        ) : items.length === 0 ? (
          <div className="py-6">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="Chưa có thông báo nào"
            />
          </div>
        ) : (
          <>
            {items.map((item) => (
              <NotificationItemRow
                key={item.id}
                item={item}
                onClick={handleItemClick}
              />
            ))}
            {loadingMore && (
              <div
                data-testid="notification-loading-more"
                className="py-3 flex justify-center items-center gap-2 text-xs text-gray-400"
              >
                <Spin size="small" />
                <span>Đang tải thêm...</span>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );

  return (
    <>
      <Popover
        content={popoverContent}
        trigger="click"
        placement="bottomRight"
        open={open}
        onOpenChange={(nextOpen) => {
          setOpen(nextOpen);
          if (nextOpen) fetchFirstPage();
        }}
        styles={{ container: { padding: 0 } }}
      >
        <button
          type="button"
          aria-label="Thông báo"
          className="inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#f1f5f9] hover:bg-slate-200/80 border-0 cursor-pointer transition-colors"
        >
          <BellOutlined style={{ fontSize: 18, color: "#334155" }} />
          {unreadCount > 0 && (
            <span className="inline-flex items-center justify-center min-w-[18px] h-[16px] px-1.5 rounded-full bg-[#ef4444] text-white text-[10px] font-bold leading-none">
              {unreadCount > 99 ? "99+" : unreadCount}
            </span>
          )}
        </button>
      </Popover>

      <UnapproveReasonModal
        detail={unapproveDetail}
        onClose={() => setUnapproveDetail(null)}
        onNavigate={handleNavigateFromModal}
      />
    </>
  );
};

export const NotificationBell = ({ user }) => {
  const notificationCtx = useNotifications();
  if (!user) return null;
  if (!notificationCtx) {
    return (
      <NotificationProvider userOverride={user}>
        <NotificationBellInner user={user} />
      </NotificationProvider>
    );
  }
  return <NotificationBellInner user={user} />;
};

export default NotificationBell;
