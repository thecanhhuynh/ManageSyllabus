/**
 * Tiện ích làm sạch khoảng trắng 2 đầu (trim) cho các ô nhập liệu và dữ liệu Form.
 */

const DEFAULT_EXCLUDED_KEYS = [
  "password",
  "new_password",
  "confirm_password",
  "client_secret",
  "token",
  "refresh_token",
];

/**
 * Chỉ cắt bỏ khoảng trắng thừa ở 2 đầu chuỗi (trim), giữ nguyên mọi khoảng trắng
 * ở giữa và ký tự xuống dòng.
 *
 * @param {any} value - Giá trị cần trim
 * @returns {any} Chuỗi đã trim hoặc giá trị ban đầu nếu không phải string
 */
export const cleanWhitespace = (value) => {
  if (typeof value !== "string") return value;
  return value.trim();
};

/**
 * Đệ quy trim khoảng trắng 2 đầu cho tất cả các trường string trong dữ liệu Form
 * trước khi gửi API (bỏ qua các trường nhạy cảm như mật khẩu, token).
 *
 * @param {any} data - Dữ liệu Form (object, array, string)
 * @param {string[]} excludedKeys - Danh sách các field không trim
 * @returns {any} Dữ liệu đã trim
 */
export const cleanFormData = (data, excludedKeys = DEFAULT_EXCLUDED_KEYS) => {
  if (data === null || data === undefined) return data;
  if (typeof data === "string") return cleanWhitespace(data);
  if (Array.isArray(data)) {
    return data.map((item) => cleanFormData(item, excludedKeys));
  }
  if (typeof data !== "object") return data;

  const cleaned = {};
  for (const [key, value] of Object.entries(data)) {
    const isExcluded = excludedKeys.some(
      (exKey) => exKey.toLowerCase() === key.toLowerCase()
    );
    if (isExcluded) {
      cleaned[key] = value;
      continue;
    }
    cleaned[key] = cleanFormData(value, excludedKeys);
  }
  return cleaned;
};
