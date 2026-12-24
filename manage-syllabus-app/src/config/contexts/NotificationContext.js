import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useRef,
  useCallback,
  useMemo,
} from "react";
import { notification } from "antd";
import cookies from "react-cookies";
import NotificationService from "../../services/notificationService";
import { endpoints } from "../Apis";
import { useAuth } from "./MyContext";

const PAGE_SIZE = 10;

export const NotificationContext = createContext(null);

const mergeUniqueNotifications = (existing, incoming, prepend = false) => {
  const ordered = prepend
    ? [...incoming, ...existing]
    : [...existing, ...incoming];
  const seen = new Set();
  return ordered.filter((item) => {
    if (!item || seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  });
};

/**
 * Provider dùng chung danh sách thông báo, số chưa đọc và 1 kết nối SSE duy nhất cho toàn bộ ứng dụng.
 */
export const NotificationProvider = ({ children, userOverride }) => {
  const { user: authUser } = useAuth();
  const activeUser = userOverride !== undefined ? userOverride : authUser;
  const userId = activeUser?.id ?? null;

  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  const isFetchingMoreRef = useRef(false);
  const seenIdsRef = useRef(new Set());
  const sseListenersRef = useRef(new Set());

  const subscribeSseEvent = useCallback((listener) => {
    if (typeof listener !== "function") return () => {};
    sseListenersRef.current.add(listener);
    return () => {
      sseListenersRef.current.delete(listener);
    };
  }, []);

  const fetchFirstPage = useCallback(async () => {
    if (!userId) return;
    try {
      setLoading(true);
      const data = await NotificationService.getNotifications(1, PAGE_SIZE);
      const loaded = Array.isArray(data?.results) ? data.results : [];
      seenIdsRef.current = new Set(loaded.map((item) => item?.id).filter((id) => id != null));
      setItems(loaded);
      setUnreadCount(Number(data?.unread_count || 0));
      setPage(1);
      setHasMore(Boolean(data?.next));
    } catch {
      // Giữ im lặng nếu tải thông báo nền lỗi tạm thời
    } finally {
      setLoading(false);
    }
  }, [userId]);

  const fetchNextPage = useCallback(async () => {
    if (!userId || !hasMore || isFetchingMoreRef.current) return;
    isFetchingMoreRef.current = true;
    setLoadingMore(true);
    try {
      const nextPage = page + 1;
      const data = await NotificationService.getNotifications(nextPage, PAGE_SIZE);
      const nextItems = Array.isArray(data?.results) ? data.results : [];
      nextItems.forEach((item) => {
        if (item?.id != null) seenIdsRef.current.add(item.id);
      });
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
  }, [userId, hasMore, page]);

  useEffect(() => {
    if (!userId) {
      seenIdsRef.current = new Set();
      setItems([]);
      setUnreadCount(0);
      setPage(1);
      setHasMore(false);
      return;
    }
    fetchFirstPage();
  }, [userId, fetchFirstPage]);

  useEffect(() => {
    if (!userId || typeof EventSource === "undefined") return undefined;
    const token = cookies.load("token");
    if (!token) return undefined;

    const baseUrl = process.env.REACT_APP_BASE_URL || "";
    const streamUrl = `${baseUrl}${endpoints["sse/sync-stream/"]}?token=${encodeURIComponent(token)}`;
    const es = new EventSource(streamUrl);

    es.onmessage = (event) => {
      if (!event?.data) return;
      let payload;
      try {
        payload = JSON.parse(event.data);
      } catch {
        return;
      }

      sseListenersRef.current.forEach((listener) => {
        try {
          listener(payload);
        } catch {
          // Cô lập lỗi của từng subscriber để không làm gián đoạn luồng SSE chung
        }
      });

      if (payload?.action !== "user_notification" || !payload.notification) {
        return;
      }
      const incoming = payload.notification;
      const isNewUnread =
        incoming.id != null &&
        !seenIdsRef.current.has(incoming.id) &&
        !incoming.is_read;
      if (incoming.id != null) {
        seenIdsRef.current.add(incoming.id);
      }
      setItems((prev) => mergeUniqueNotifications(prev, [incoming], true));
      if (isNewUnread) {
        setUnreadCount((cnt) => cnt + 1);
      }
      notification.info({
        title: "Thông báo mới",
        description: incoming.message,
        placement: "bottomRight",
        duration: 4,
      });
    };

    es.onerror = () => {
      if (!cookies.load("token")) {
        es.close();
      }
    };

    return () => es.close();
  }, [userId]);

  const markAsRead = useCallback(async (item) => {
    if (!item || item.is_read) return;
    setItems((prev) =>
      prev.map((x) => (x.id === item.id ? { ...x, is_read: true } : x)),
    );
    setUnreadCount((prev) => Math.max(0, prev - 1));
    try {
      await NotificationService.markAsRead(item.id);
    } catch {
      // Đã cập nhật lạc quan trên UI
    }
  }, []);

  const markAllAsRead = useCallback(async () => {
    if (unreadCount === 0) return;
    setItems((prev) => prev.map((x) => ({ ...x, is_read: true })));
    setUnreadCount(0);
    try {
      await NotificationService.markAllAsRead();
    } catch {
      // Giữ trạng thái UI và sẽ đồng bộ lại ở lần tải sau
    }
  }, [unreadCount]);

  const contextValue = useMemo(
    () => ({
      items,
      unreadCount,
      hasMore,
      loading,
      loadingMore,
      fetchFirstPage,
      fetchNextPage,
      markAsRead,
      markAllAsRead,
      subscribeSseEvent,
    }),
    [
      items,
      unreadCount,
      hasMore,
      loading,
      loadingMore,
      fetchFirstPage,
      fetchNextPage,
      markAsRead,
      markAllAsRead,
      subscribeSseEvent,
    ],
  );

  return (
    <NotificationContext.Provider value={contextValue}>
      {children}
    </NotificationContext.Provider>
  );
};

export const useNotifications = () => useContext(NotificationContext);
