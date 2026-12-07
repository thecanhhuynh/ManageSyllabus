import React, { useState, useEffect, useRef, useCallback } from "react";
import { Button, Popover, Spin, Empty, notification } from "antd";
import { BellOutlined, CheckOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import cookies from "react-cookies";
import dayjs from "dayjs";
import NotificationService from "../../services/notificationService";
import { endpoints } from "../../config/Apis";

const PAGE_SIZE = 10;
const SCROLL_THRESHOLD_PX = 40;
const SCROLL_DEBOUNCE_MS = 250;

// [Kỹ thuật: Deduplication với Set - O(n)]
// Gộp thông báo từ SSE realtime (prepend) và phân trang cuộn xuống (append),
// dùng Set để loại bỏ bản ghi trùng ID trong O(n) thay vì dùng mảng lồng O(n^2).
const mergeUniqueNotifications = (existing, incoming, prepend = false) => {
  const ordered = prepend ? [...incoming, ...existing] : [...existing, ...incoming];
  const seen = new Set();
  return ordered.filter((item) => {
    if (!item || seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  });
};

/**
 * Định dạng thời gian tạo thông báo sang dạng tương đối (phút/giờ trước)
 * hoặc định dạng DD/MM/YYYY HH:mm nếu quá 24 giờ.
 *
 * @param {string} isoDate - Chuỗi thời gian ISO 8601.
 * @returns {string} Chuỗi thời gian hiển thị cho người dùng.
 */
const formatNotificationTime = (isoDate) => {
  if (!isoDate) return "";
  const diffMin = dayjs().diff(dayjs(isoDate), "minute");
  if (diffMin < 1) return "Vừa xong";
  if (diffMin < 60) return `${diffMin} phút trước`;
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) return `${diffHours} giờ trước`;
  return dayjs(isoDate).format("DD/MM/YYYY HH:mm");
};

/**
 * Hiển thị một dòng thông báo trong popover kèm dấu chấm chưa đọc và hỗ trợ chọn bằng bàn phím.
 */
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
      <div className={`text-xs leading-snug ${item.is_read ? "text-gray-600" : "text-gray-900 font-medium"}`}>
        {item.message}
      </div>
      <div className="text-[11px] text-gray-400 mt-1">
        {formatNotificationTime(item.created_at)}
      </div>
    </div>
  </div>
);

/**
 * Component chuông thông báo trên header, hỗ trợ nhận thông báo realtime qua SSE,
 * phân trang cuộn vô hạn và đánh dấu đã đọc.
 */
export const NotificationBell = ({ user }) => {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  const scrollTimerRef = useRef(null);
  const isFetchingMoreRef = useRef(false);

  /**
   * Tải trang thông báo đầu tiên và đồng bộ lại số lượng chưa đọc.
   */
  const fetchFirstPage = useCallback(async () => {
    if (!user) return;
    try {
      setLoading(true);
      const data = await NotificationService.getNotifications(1, PAGE_SIZE);
      setItems(Array.isArray(data?.results) ? data.results : []);
      setUnreadCount(Number(data?.unread_count || 0));
      setPage(1);
      setHasMore(Boolean(data?.next));
    } catch {
      // Giữ im lặng nếu tải thông báo nền lỗi tạm thời
    } finally {
      setLoading(false);
    }
  }, [user]);

  /**
   * Tải trang thông báo kế tiếp khi cuộn xuống cuối danh sách và gộp không trùng lặp.
   */
  const fetchNextPage = useCallback(async () => {
    if (!user || !hasMore || isFetchingMoreRef.current) return;
    isFetchingMoreRef.current = true;
    setLoadingMore(true);
    try {
      const nextPage = page + 1;
      const data = await NotificationService.getNotifications(nextPage, PAGE_SIZE);
      const nextItems = Array.isArray(data?.results) ? data.results : [];
      setItems((prev) => mergeUniqueNotifications(prev, nextItems, false));
      if (typeof data?.unread_count === "number") {
        setUnreadCount(data.unread_count);
      }
      setPage(nextPage);
      setHasMore(Boolean(data?.next));
    } catch {
      // Bỏ qua lỗi mạng tạm thời khi cuộn tải thêm
    } finally {
      isFetchingMoreRef.current = false;
      setLoadingMore(false);
    }
  }, [user, hasMore, page]);

  useEffect(() => {
    fetchFirstPage();
  }, [fetchFirstPage]);

  useEffect(() => {
    return () => {
      if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!user || typeof EventSource === "undefined") return undefined;
    const token = cookies.load("token");
    if (!token) return undefined;

    const baseUrl = process.env.REACT_APP_BASE_URL || "";
    const streamUrl = `${baseUrl}${endpoints["sse/sync-stream/"]}?token=${encodeURIComponent(token)}`;
    const es = new EventSource(streamUrl);

    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload?.action !== "user_notification" || !payload.notification) return;
        const incoming = payload.notification;
        setItems((prev) => {
          const exists = prev.some((x) => x.id === incoming.id);
          if (!exists && !incoming.is_read) {
            setUnreadCount((cnt) => cnt + 1);
          }
          return mergeUniqueNotifications(prev, [incoming], true);
        });
        notification.info({
          title: "Thông báo mới",
          description: incoming.message,
          placement: "bottomRight",
          duration: 4,
        });
      } catch {
        // Bỏ qua payload SSE không hợp lệ
      }
    };

    return () => es.close();
  }, [user]);

  // [Kỹ thuật: Debounced Infinite Scroll & useRef Concurrency Lock]
  // Khi cuộn cách đáy <= 40px, dùng setTimeout (250ms) để gom sự kiện onScroll
  // liên tiếp thành 1 lần gọi API; khóa `isFetchingMoreRef` (useRef cập nhật
  // đồng bộ, không gây re-render) ngăn gọi trùng trang khi request đang chạy.
  const handleScroll = (e) => {
    if (!hasMore || isFetchingMoreRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = e.currentTarget;
    if (scrollHeight - scrollTop - clientHeight > SCROLL_THRESHOLD_PX) return;

    if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current);
    scrollTimerRef.current = setTimeout(() => {
      fetchNextPage();
    }, SCROLL_DEBOUNCE_MS);
  };

  // [Kỹ thuật: Optimistic UI Update & Open Redirect Guard]
  // Cập nhật ngay trạng thái đã đọc và giảm badge trước khi chờ API phản hồi
  // để tạo cảm giác mượt; chỉ điều hướng nội bộ khi URL bắt đầu bằng "/" nhằm
  // chặn lỗ hổng Open Redirect (chuyển hướng sang domain độc hại bên ngoài).
  const handleItemClick = async (item) => {
    if (!item) return;
    if (!item.is_read) {
      setItems((prev) =>
        prev.map((x) => (x.id === item.id ? { ...x, is_read: true } : x)),
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
      try {
        await NotificationService.markAsRead(item.id);
      } catch {
        // Đã cập nhật lạc quan trên UI
      }
    }
    setOpen(false);
    if (item.redirect_url && item.redirect_url.startsWith("/")) {
      navigate(item.redirect_url);
    }
  };

  /**
   * Đánh dấu toàn bộ thông báo là đã đọc với cập nhật lạc quan trên giao diện.
   */
  const handleMarkAllRead = async () => {
    if (unreadCount === 0) return;
    setItems((prev) => prev.map((x) => ({ ...x, is_read: true })));
    setUnreadCount(0);
    try {
      await NotificationService.markAllAsRead();
    } catch {
      // Giữ trạng thái UI và sẽ đồng bộ lại ở lần tải sau
    }
  };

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
            onClick={handleMarkAllRead}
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

  if (!user) return null;

  return (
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
  );
};

export default NotificationBell;
