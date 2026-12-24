/**
 * Helper chuẩn hóa trích xuất thông báo thành công (`msg`) và lỗi (`err_msg`)
 * từ phản hồi API (Django JSON và Spring Boot plain-text).
 */

const flattenErrorValue = (value) => {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value.trim();
  if (Array.isArray(value)) {
    return value.map(flattenErrorValue).filter(Boolean).join("; ");
  }
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, val]) => {
        const text = flattenErrorValue(val);
        return text ? `${key}: ${text}` : "";
      })
      .filter(Boolean)
      .join("; ");
  }
  return String(value).trim();
};

/**
 * Trích xuất thông báo thành công theo chuẩn `res.data.msg` (hoặc string thuần từ Spring Boot).
 */
export const getApiSuccessMessage = (response, fallback = "Thao tác thành công!") => {
  const data = response?.data !== undefined ? response.data : response;
  if (typeof data === "string" && data.trim()) {
    return data.trim();
  }
  if (data && typeof data === "object") {
    const text = flattenErrorValue(data.msg ?? data.message);
    if (text) return text;
  }
  return fallback;
};

const translateClientError = (err) => {
  const code = err?.code;
  const msg = typeof err?.message === "string" ? err.message.trim() : "";
  if (code === "ERR_NETWORK" || /^network error$/i.test(msg)) {
    return "Không thể kết nối đến máy chủ. Vui lòng kiểm tra lại mạng.";
  }
  if (code === "ECONNABORTED" || /^timeout of \d+ms exceeded/i.test(msg)) {
    return "Quá thời gian chờ phản hồi từ máy chủ. Vui lòng thử lại.";
  }
  const statusMatch = msg.match(/^Request failed with status code (\d+)/i);
  if (statusMatch) {
    return `Yêu cầu thất bại (mã lỗi ${statusMatch[1]}). Vui lòng thử lại.`;
  }
  return msg;
};

/**
 * Trích xuất thông báo lỗi theo chuẩn `err.response.data.err_msg` (hỗ trợ cả Spring Boot & lỗi mạng).
 */
export const getApiErrorMessage = (err, fallback = "Đã có lỗi xảy ra, vui lòng thử lại.") => {
  const data = err?.response?.data;
  if (typeof data === "string" && data.trim()) {
    return data.trim();
  }
  if (data && typeof data === "object") {
    const direct = flattenErrorValue(
      data.err_msg ?? data.error_description ?? data.error ?? data.detail,
    );
    if (direct) return direct;
    const flattened = flattenErrorValue(data);
    if (flattened) return flattened;
  }
  const clientMsg = translateClientError(err);
  if (clientMsg) {
    return clientMsg;
  }
  return fallback;
};
