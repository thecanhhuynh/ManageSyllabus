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

const isHtmlPayload = (text) => {
  const lower = text.slice(0, 256).trim().toLowerCase();
  return lower.startsWith("<!doctype") || lower.startsWith("<html");
};

export const getApiErrorMessage = (err, fallback = "Đã có lỗi xảy ra, vui lòng thử lại.") => {
  const data = err?.response?.data;
  if (typeof data === "string" && data.trim()) {
    if (!isHtmlPayload(data)) {
      return data.trim();
    }
    return translateClientError(err) || fallback;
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

export const extractBlobErrorMessage = async (
  err,
  fallback = "Đã có lỗi xảy ra, vui lòng thử lại.",
) => {
  const data = err?.response?.data;
  if (data instanceof Blob) {
    try {
      const text = (await data.text()).trim();
      if (!text) return fallback;
      try {
        const parsed = JSON.parse(text);
        const direct = flattenErrorValue(
          parsed?.err_msg ?? parsed?.error_description ?? parsed?.error ?? parsed?.detail,
        );
        if (direct) return direct;
      } catch {
        return text;
      }
    } catch {
    }
  }
  return getApiErrorMessage(err, fallback);
};
