/**
 * Bộ đệm LRU (Least Recently Used) giới hạn dung lượng trên bộ nhớ trình duyệt,
 * dùng chung cho cache Preview Inline AST và Preview DOCX Blob.
 */
export const createLruCache = (maxEntries = 50) => {
  const limit = Math.max(1, Number(maxEntries) || 50);
  const store = new Map();

  const get = (key) => {
    if (!store.has(key)) return null;
    const value = store.get(key);
    store.delete(key);
    store.set(key, value);
    return value;
  };

  const set = (key, value) => {
    if (value === null || value === undefined) return;
    if (store.has(key)) {
      store.delete(key);
    }
    store.set(key, value);
    if (store.size > limit) {
      const oldestKey = store.keys().next().value;
      store.delete(oldestKey);
    }
  };

  const clear = () => {
    store.clear();
  };

  return {
    get,
    set,
    has: (key) => store.has(key),
    clear,
    get size() {
      return store.size;
    },
  };
};
