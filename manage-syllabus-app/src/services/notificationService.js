import { authApis, endpoints } from "../config/Apis";

const NotificationService = {
  getNotifications: async (page = 1, pageSize = 10) => {
    const res = await authApis().get(endpoints.notifications, {
      params: { page, page_size: pageSize },
    });
    return res.data;
  },

  markAsRead: async (id) => {
    const res = await authApis().patch(endpoints["notification-read"](id));
    return res.data;
  },

  markAllAsRead: async () => {
    const res = await authApis().post(endpoints["notifications-read-all"]);
    return res.data;
  },
};

export default NotificationService;
