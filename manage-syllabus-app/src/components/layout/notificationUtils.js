export const MAX_REASON_PREVIEW_LENGTH = 60;

const UNAPPROVE_WITH_REASON_REGEX =
  /^Đề cương "([^"]+)" bị hủy phê duyệt(?:(,\s*l[iíý]\s*do))?:\s*([\s\S]+)$/i;

const UNAPPROVE_NO_REASON_REGEX =
  /^Đề cương "([^"]+)" bị hủy phê duyệt\.?$/i;

export const parseUnapproveNotification = (message) => {
  if (!message || typeof message !== "string") return null;
  const trimmed = message.trim();

  const withReasonMatch = trimmed.match(UNAPPROVE_WITH_REASON_REGEX);
  if (withReasonMatch) {
    const isExplicitLabel = Boolean(withReasonMatch[2]);
    const rawReason = withReasonMatch[3].trim();
    const cleanedReason = isExplicitLabel
      ? rawReason
      : rawReason.replace(/\.$/, "").trim();
    return {
      syllabusName: withReasonMatch[1],
      reason: cleanedReason,
    };
  }

  const noReasonMatch = trimmed.match(UNAPPROVE_NO_REASON_REGEX);
  if (!noReasonMatch) return null;

  return {
    syllabusName: noReasonMatch[1],
    reason: "",
  };
};

export const truncateReason = (
  reason,
  maxLength = MAX_REASON_PREVIEW_LENGTH,
) => {
  if (!reason) return {text: "", isTruncated: false};
  const normalized = reason.replace(/\s+/g, " ").trim();
  if (normalized.length <= maxLength) {
    return {text: normalized, isTruncated: false};
  }
  return {
    text: `${normalized.slice(0, maxLength).trimEnd()}...`,
    isTruncated: true,
  };
};

export const formatNotificationPreview = (
  message,
  maxLength = MAX_REASON_PREVIEW_LENGTH,
) => {
  const parsed = parseUnapproveNotification(message);
  if (!parsed) return message || "";
  if (!parsed.reason) {
    return `Đề cương "${parsed.syllabusName}" bị hủy phê duyệt`;
  }
  const {text} = truncateReason(parsed.reason, maxLength);
  return `Đề cương "${parsed.syllabusName}" bị hủy phê duyệt, lí do: ${text}`;
};
