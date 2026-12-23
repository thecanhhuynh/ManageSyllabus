import axios from "axios";
import cookies from "react-cookies";
/**
 * Tập hợp các đường dẫn endpoint API của hệ thống (Django và Spring Boot).
 */
export const endpoints = {
  login: "/o/token/",
  register: "/api/auth/register/",
  profile: "/users/current-user/",
  "change-password": "/users/change-password/",
  syllabuses: "/syllabuses/",
  "syllabus-detail": (syllabusId) => `/syllabuses/${syllabusId}/`,
  "syllabus-clos": (syllabusId) => `/syllabuses/${syllabusId}/clos/`,
  "syllabus-assessments": (syllabusId) =>
    `/syllabuses/${syllabusId}/assessments/`,
  "syllabus-learning-materials": (syllabusId) =>
    `/syllabuses/${syllabusId}/learning-materials/`,
  faculties: "/faculties/",
  "update-faculty": (facultyId) => `/faculties/${facultyId}/`,
  subjects: "/subjects/",
  "update-subject": (subjectId) => `/subjects/${subjectId}/`,
  "attribute-groups": "/attribute-groups/",
  "attribute-group-detail": (id) => `/attribute-groups/${id}/`,
  "attribute-group-values": (id) => `/attribute-groups/${id}/values/`,
  "attribute-group-value-detail": (id, valId) => `/attribute-groups/${id}/values/${valId}/`,
  "type-requirements": "/type-requirements/",
  "programme-learning-outcomes": "/programme-learning-outcomes/",
  "learning-materials": "/learning-materials/",
  "type-materials": "/type-learning-materials/",
  "schedule-groups": "/schedule-groups/",
  majors: "/majors/",
  "update-major": (majorId) => `/majors/${majorId}/`,
  "training-programs": "/training-programs/",
  "update-training-program": (trainingProgramId) =>
    `/training-programs/${trainingProgramId}/`,
  "syllabuses-programs": (programId) =>
    `/training-programs/${programId}/syllabuses/`,
  lecturers: "/lecturers/",
  templates: "/templates/",
  "clone-templates": (templateId) => `/templates/${templateId}/clone/`,
  "publish-template": (templateId) => `/publish-template/${templateId}`,
  "template-style-config": (templateId) => `/templates/${templateId}/style-config/`,
  "template-publish-style": (templateId) => `/templates/${templateId}/publish-style/`,
  "template-notify-published": (templateId) => `/templates/${templateId}/notify-published/`,
  "template-upload-docx": (templateId) => `/templates/${templateId}/upload-docx/`,
  "template-preview": (templateId) => `/templates/${templateId}/preview/`,
  "template-blocks": (templateId) => `/templates/${templateId}/blocks/`,
  blocks: "/blocks/",
  "block-detail": (blockId) => `/blocks/${blockId}/`,
  "template-custom-columns": (templateId) => `/templates/${templateId}/custom-columns/`,
  "custom-columns": "/custom-columns/",
  "custom-column-detail": (columnId) => `/custom-columns/${columnId}/`,
  "template-header-footer": (templateId) => `/templates/${templateId}/header-footer/`,
  "template-upload-logo": (templateId) => `/templates/${templateId}/upload-logo/`,
  "template-delete-logo": (templateId) => `/templates/${templateId}/delete-logo/`,
  "template-main-section-style": (templateId, msId) => `/templates/${templateId}/main-sections/${msId}/style/`,
  "template-bulk-spacing": (templateId) => `/templates/${templateId}/bulk-spacing/`,
  "template-rollback-bulk-spacing": (templateId) => `/templates/${templateId}/rollback-bulk-spacing/`,
  "syllabus-custom-values": (syllabusId) => `/syllabuses/${syllabusId}/custom-values/`,
  "export-docx": (syllabusId) => `/export-syllabus/${syllabusId}/`,
  "sse/sync-stream/": "/sse/sync-stream/",
  "admin-users": "/admin/users/",
  "admin-user-detail": (id) => `/admin/users/${id}/`,
  "admin-user-activate": (id) => `/admin/users/${id}/activate/`,
  "user-signature": "/users/signature/",
  "syllabus-signatures": (id) => `/syllabuses/${id}/signatures/`,
  "syllabus-sign": (id) => `/syllabuses/${id}/sign/`,
  "syllabus-validation-status": (id) => `/syllabuses/${id}/validation-status/`,
  "syllabus-approve": (id) => `/syllabuses/${id}/approve/`,
  "syllabus-unapprove": (id) => `/syllabuses/${id}/unapprove/`,
  notifications: "/notifications/",
  "notification-read": (id) => `/notifications/${id}/read/`,
  "notifications-read-all": "/notifications/read-all/",
};
const CLIENT_ID = process.env.REACT_APP_CLIENT_ID;
const CLIENT_SECRET = process.env.REACT_APP_CLIENT_SECRET;
export default axios.create({
  baseURL: process.env.REACT_APP_BASE_URL,
});

let refreshPromise = null;

/**
 * Xóa toàn bộ cookie lưu access token và refresh token.
 */
const clearAuthCookies = () => {
  cookies.remove("token", {path: "/"});
  cookies.remove("refresh_token", {path: "/"});
  cookies.remove("refreshToken", {path: "/"});
};

/**
 * Xóa cookie xác thực và chuyển hướng trình duyệt về trang đăng nhập.
 */
const redirectToLogin = () => {
  clearAuthCookies();
  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
};

/**
 * Gửi refresh token lên endpoint OAuth2 để cấp mới access token và cập nhật cookie.
 *
 * @param {string} refreshToken - Refresh token hiện tại.
 * @returns {Promise<string>} Access token mới nhận được từ server.
 */
const requestNewAccessToken = async (refreshToken) => {
  const res = await axios.post(
    `${process.env.REACT_APP_BASE_URL}/o/token/`,
    new URLSearchParams({
      grant_type: "refresh_token",
      refresh_token: refreshToken,
      client_id: CLIENT_ID,
      client_secret: CLIENT_SECRET,
    }),
    {
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
    },
  );

  const newToken = res?.data?.access_token;
  if (!newToken) {
    throw new Error("No access token returned from refresh");
  }

  cookies.save("token", newToken, {path: "/"});
  if (res.data?.refresh_token) {
    cookies.save("refresh_token", res.data.refresh_token, {path: "/"});
    cookies.remove("refreshToken", {path: "/"});
  }
  return newToken;
};

/**
 * Tạo axios instance gọi backend Django có đính kèm Bearer token và interceptor
 * tự động làm mới token khi nhận phản hồi 401.
 *
 * @returns {import("axios").AxiosInstance} Axios instance đã cấu hình xác thực.
 */
export const authApis = () => {
  const token = cookies.load("token");
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const instance = axios.create({
    baseURL: process.env.REACT_APP_BASE_URL,
    timeout: 30000,
    headers,
  });

  instance.interceptors.response.use(
    (response) => response,
    async (error) => {
      const originalRequest = error.config;
      const is401 = error?.response?.status === 401;

      if (!is401 || originalRequest?._retry) {
        return Promise.reject(error);
      }

      originalRequest._retry = true;
      const refreshToken =
        cookies.load("refresh_token") || cookies.load("refreshToken");

      if (!refreshToken) {
        redirectToLogin();
        return Promise.reject(error);
      }

      try {
        if (!refreshPromise) {
          refreshPromise = requestNewAccessToken(refreshToken).finally(() => {
            refreshPromise = null;
          });
        }

        const newToken = await refreshPromise;
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return instance(originalRequest);
      } catch (refreshErr) {
        console.error("Refresh token expired or failed", refreshErr);
        redirectToLogin();
        return Promise.reject(refreshErr);
      }
    },
  );

  return instance;
};
export {CLIENT_ID, CLIENT_SECRET};

/**
 * Tạo axios instance gọi dịch vụ Spring Boot kèm interceptor tự động gắn Bearer token.
 *
 * @returns {import("axios").AxiosInstance} Axios instance kết nối Spring API.
 */
export const springApi = () => {
  const instance = axios.create({
    baseURL: process.env.REACT_APP_SPRING_API_URL,
    timeout: 60000,
  });

  instance.interceptors.request.use(
    (config) => {
      const token = cookies.load("token");

      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }

      return config;
    },
    (error) => Promise.reject(error),
  );

  return instance;
};
