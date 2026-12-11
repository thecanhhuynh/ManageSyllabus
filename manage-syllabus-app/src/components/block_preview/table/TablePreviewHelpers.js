const getMatrixCellWidth = (ci) => (ci === 0 ? "54px" : "56px");

/**
 * Tính chiều rộng CSS của một ô bảng theo phần trăm cột (có cộng dồn khi colspan > 1) hoặc bảng ma trận/key-value.
 */
export const getCellWidth = (customPercentages, isKeyValue, isMatrix, ci, colspan = 1) => {
  if (isMatrix) return getMatrixCellWidth(ci);
  if (customPercentages) {
    const span = Math.max(1, colspan || 1);
    if (span === 1) return `${customPercentages[ci].toFixed(1)}%`;
    const slice = customPercentages.slice(ci, ci + span);
    const total = slice.reduce((acc, w) => acc + (w || 0), 0);
    return total > 0 ? `${total.toFixed(1)}%` : undefined;
  }
  if (isKeyValue) return ci === 0 ? "35%" : "65%";
  return undefined;
};

export const getCellPadding = (isBorderless, isMatrix, isLegend) => {
  if (isLegend) return "3px 16px";
  if (isBorderless) return "2px 20px 2px 0";
  if (isMatrix) return "4px 4px";
  return "6px 8px";
};

export const getCellMinWidth = (isMatrix, isFixedLayout, ci, isLegend) => {
  if (isLegend) return "160px";
  if (isMatrix) return ci === 0 ? "50px" : "52px";
  if (isFixedLayout) return "55px";
  return "80px";
};

/**
 * Chuyển chuỗi công thức trọng số độ rộng thành mảng tỷ lệ phần trăm (%) tương ứng số cột.
 */
export const getPercentages = (isBorderless, isMatrix, formula, numCols) => {
  if (isBorderless || isMatrix || !formula || typeof formula !== "string") return null;
  const matches = formula.match(/\d+(?:\.\d+)?/g);
  if (!matches || matches.length !== numCols) return null;
  const weights = matches.map((n) => parseFloat(n)).filter((n) => n > 0);
  if (weights.length !== numCols) return null;
  const sum = weights.reduce((acc, w) => acc + w, 0);
  if (sum <= 0) return null;
  return weights.map((w) => (w / sum) * 100);
};

export const getMinTableWidth = (isBorderless, isMatrix, numCols) => {
  if (isBorderless || isMatrix) return "auto";
  if (numCols <= 3) return "100%";
  if (numCols === 4) return "560px";
  if (numCols === 5) return "680px";
  return Math.max(800, numCols * 115);
};

export const getEffectiveAlignment = (isMatrix, currentAlign, cellAlign) => {
  if (isMatrix) return "center";
  if (currentAlign) return currentAlign.toLowerCase();
  return (cellAlign || "left").toLowerCase();
};
