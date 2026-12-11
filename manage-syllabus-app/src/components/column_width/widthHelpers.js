/**
 * Tách chuỗi công thức độ rộng (VD: "2 3 7") thành mảng trọng số dương.
 */
export const parseWeights = (raw) => {
  if (!raw || typeof raw !== "string") return [];
  const matches = raw.match(/\d+(?:\.\d+)?/g);
  if (!matches) return [];
  return matches.map((n) => parseFloat(n)).filter((n) => n > 0);
};

/**
 * Điều chỉnh tỷ lệ cặp cột liền kề khi kéo viền, giữ nguyên tổng trọng số và kẹp ngưỡng tối thiểu.
 */
export const resizeAdjacentWeights = (
  weights,
  leftIndex,
  deltaRatio,
  minPct = null
) => {
  if (!Array.isArray(weights) || weights.length < 2) return weights || [];
  if (leftIndex < 0 || leftIndex >= weights.length - 1) return [...weights];
  const total = weights.reduce((acc, w) => acc + w, 0);
  if (total <= 0) return [...weights];

  const effectiveMinPct = minPct ?? (weights.length >= 8 ? 3 : 5);
  const minWeight = (total * effectiveMinPct) / 100;
  const pairSum = weights[leftIndex] + weights[leftIndex + 1];
  const safeMin = Math.min(minWeight, pairSum / 2);

  const rawLeft = weights[leftIndex] + deltaRatio * total;
  const clampedLeft = Math.max(safeMin, Math.min(pairSum - safeMin, rawLeft));
  const roundedLeft = Number(clampedLeft.toFixed(1));
  const roundedRight = Number((pairSum - roundedLeft).toFixed(1));
  if (roundedLeft <= 0 || roundedRight <= 0) return [...weights];

  const next = [...weights];
  next[leftIndex] = roundedLeft;
  next[leftIndex + 1] = roundedRight;
  return next;
};
