import { useState, useRef, useCallback, useEffect } from "react";

const areSnapshotsEqual = (a, b) => {
  if (a === b) return true;
  if (!a || !b) return false;
  return JSON.stringify(a) === JSON.stringify(b);
};

const readStoredStack = (storageKey) => {
  if (!storageKey || typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(storageKey);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return null;
    return {
      undoStack: Array.isArray(parsed.undoStack) ? parsed.undoStack : [],
      redoStack: Array.isArray(parsed.redoStack) ? parsed.redoStack : [],
      lastPushed: parsed.lastPushed ?? null,
    };
  } catch {
    return null;
  }
};

const writeStoredStack = (storageKey, undoStack, redoStack, lastPushed) => {
  if (!storageKey || typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(
      storageKey,
      JSON.stringify({ undoStack, redoStack, lastPushed }),
    );
  } catch {
    // Bỏ qua nếu sessionStorage đầy hoặc không khả dụng
  }
};

/**
 * Custom hook quản lý ngăn xếp lịch sử hoàn tác (undo) và làm lại (redo),
 * hỗ trợ tùy chọn lưu tạm theo phiên trên sessionStorage qua `options.storageKey`.
 */
export const useHistoryStack = (maxLimit = 40, options = {}) => {
  const storageKey = options?.storageKey || null;
  const initialStored = readStoredStack(storageKey);

  const undoStackRef = useRef(initialStored?.undoStack || []);
  const redoStackRef = useRef(initialStored?.redoStack || []);
  const lastPushedRef = useRef(initialStored?.lastPushed ?? null);

  const [undoCount, setUndoCount] = useState(undoStackRef.current.length);
  const [canUndo, setCanUndo] = useState(undoStackRef.current.length > 0);
  const [canRedo, setCanRedo] = useState(redoStackRef.current.length > 0);

  const syncFlags = useCallback(() => {
    const count = undoStackRef.current.length;
    setUndoCount(count);
    setCanUndo(count > 0);
    setCanRedo(redoStackRef.current.length > 0);
    writeStoredStack(
      storageKey,
      undoStackRef.current,
      redoStackRef.current,
      lastPushedRef.current,
    );
  }, [storageKey]);

  useEffect(() => {
    if (!storageKey) return;
    const stored = readStoredStack(storageKey);
    undoStackRef.current = stored?.undoStack || [];
    redoStackRef.current = stored?.redoStack || [];
    lastPushedRef.current = stored?.lastPushed ?? null;
    setUndoCount(undoStackRef.current.length);
    setCanUndo(undoStackRef.current.length > 0);
    setCanRedo(redoStackRef.current.length > 0);
  }, [storageKey]);

  const pushSnapshot = useCallback(
    (snapshot) => {
      if (!snapshot) return;
      if (areSnapshotsEqual(snapshot, lastPushedRef.current)) return;
      if (lastPushedRef.current !== null) {
        undoStackRef.current.push(lastPushedRef.current);
        if (undoStackRef.current.length > maxLimit) {
          undoStackRef.current.shift();
        }
      }
      lastPushedRef.current = snapshot;
      redoStackRef.current = [];
      syncFlags();
    },
    [maxLimit, syncFlags],
  );

  const pushEntry = useCallback(
    (snapshot) => {
      if (!snapshot) return;
      undoStackRef.current.push(snapshot);
      if (undoStackRef.current.length > maxLimit) {
        undoStackRef.current.shift();
      }
      redoStackRef.current = [];
      syncFlags();
    },
    [maxLimit, syncFlags],
  );

  const undo = useCallback(
    (currentSnapshot) => {
      if (undoStackRef.current.length === 0) return null;
      const previous = undoStackRef.current.pop();
      if (currentSnapshot) {
        redoStackRef.current.push(currentSnapshot);
      }
      lastPushedRef.current = previous;
      syncFlags();
      return previous;
    },
    [syncFlags],
  );

  const redo = useCallback(
    (currentSnapshot) => {
      if (redoStackRef.current.length === 0) return null;
      const next = redoStackRef.current.pop();
      if (currentSnapshot) {
        undoStackRef.current.push(currentSnapshot);
      }
      lastPushedRef.current = next;
      syncFlags();
      return next;
    },
    [syncFlags],
  );

  const reset = useCallback(
    (initialSnapshot = null) => {
      undoStackRef.current = [];
      redoStackRef.current = [];
      lastPushedRef.current = initialSnapshot;
      syncFlags();
    },
    [syncFlags],
  );

  return {
    pushSnapshot,
    pushEntry,
    undo,
    redo,
    reset,
    canUndo,
    canRedo,
    undoCount,
  };
};

export default useHistoryStack;
