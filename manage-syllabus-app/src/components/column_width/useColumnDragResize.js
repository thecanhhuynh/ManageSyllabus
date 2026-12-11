import { useState, useRef, useCallback, useMemo } from "react";
import { resizeAdjacentWeights } from "./widthHelpers";

const toPercentages = (weights) => {
  if (!Array.isArray(weights) || weights.length === 0) return null;
  const total = weights.reduce((acc, w) => acc + w, 0);
  if (total <= 0) return null;
  return weights.map((w) => (w / total) * 100);
};

/**
 * Hook quản lý thao tác kéo viền cột (mousedown/mousemove/mouseup) bằng requestAnimationFrame
 * và commit công thức độ rộng mới khi thả chuột.
 */
export const useColumnDragResize = ({ containerRef, weights, disabled = false, onCommit }) => {
  const [dragWeights, setDragWeights] = useState(null);
  const [activeIndex, setActiveIndex] = useState(null);
  const latestRef = useRef(null);

  const startResize = useCallback(
    (e, leftIndex) => {
      if (disabled || !onCommit || !containerRef?.current) return;
      if (!Array.isArray(weights) || weights.length < 2) return;
      if (leftIndex < 0 || leftIndex >= weights.length - 1) return;

      e.preventDefault();
      e.stopPropagation();

      const startX = e.clientX;
      const containerWidth = containerRef.current.getBoundingClientRect().width || 1;
      const initialWeights = [...weights];
      let rafId = null;
      latestRef.current = null;
      setActiveIndex(leftIndex);
      document.body.style.cursor = "col-resize";

      const handleMove = (moveEvent) => {
        if (rafId) cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(() => {
          const deltaRatio = (moveEvent.clientX - startX) / containerWidth;
          const next = resizeAdjacentWeights(initialWeights, leftIndex, deltaRatio);
          latestRef.current = next;
          setDragWeights(next);
        });
      };

      const handleUp = () => {
        if (rafId) cancelAnimationFrame(rafId);
        document.removeEventListener("mousemove", handleMove);
        document.removeEventListener("mouseup", handleUp);
        document.body.style.cursor = "";
        setActiveIndex(null);
        setDragWeights(null);
        if (latestRef.current) {
          onCommit(latestRef.current.join(" "));
          latestRef.current = null;
        }
      };

      document.addEventListener("mousemove", handleMove);
      document.addEventListener("mouseup", handleUp);
    },
    [containerRef, weights, disabled, onCommit]
  );

  const dragPercentages = useMemo(() => toPercentages(dragWeights), [dragWeights]);

  return { dragWeights, dragPercentages, activeIndex, startResize };
};

export default useColumnDragResize;
