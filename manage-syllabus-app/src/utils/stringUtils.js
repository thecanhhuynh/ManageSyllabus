const DEFAULT_EXCLUDED_KEYS = [
  "password",
  "new_password",
  "confirm_password",
  "client_secret",
  "token",
  "refresh_token",
];

export const cleanWhitespace = (value) => {
  if (typeof value !== "string") return value;
  return value.trim();
};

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
