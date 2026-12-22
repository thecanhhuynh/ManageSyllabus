import React, { useState, useEffect } from "react";
import { Spin } from "antd";
import { DangerAlert, WarningAlert } from "../common";
import { previewInlineBlock } from "../../services/blockService";
import { getApiErrorMessage } from "../../utils/apiMessage";
import { createLruCache } from "../../utils/lruCache";
import ParagraphRenderer from "./ParagraphRenderer";
import TableRenderer from "./table/TablePreviewRenderer";

export { ParagraphRenderer, TableRenderer };

const INLINE_PREVIEW_CACHE = createLruCache(50);

export const clearInlinePreviewCache = () => {
  INLINE_PREVIEW_CACHE.clear();
};

const useBlockPreview = (
  templateId,
  blockId,
  titleStyle,
  contentStyle,
  customColumns,
  debounceMs,
  initialData,
  withContext = false,
  blockConfig = undefined
) => {
  const [previewData, setPreviewData] = useState(initialData);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const titleKey = JSON.stringify(titleStyle || {});
  const contentKey = JSON.stringify(contentStyle || {});
  const customKey = JSON.stringify(customColumns || []);
  const configKey = JSON.stringify(blockConfig || {});
  const cacheKey = JSON.stringify([
    templateId,
    blockId,
    titleKey,
    contentKey,
    customKey,
    Boolean(withContext),
    configKey,
  ]);

  useEffect(() => {
    if (initialData || !blockId || !templateId) return undefined;

    const cached = INLINE_PREVIEW_CACHE.get(cacheKey);
    if (cached) {
      setPreviewData(cached);
      setError(null);
      setLoading(false);
      return undefined;
    }

    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await previewInlineBlock(
          templateId,
          blockId,
          {
            title_style: JSON.parse(titleKey),
            content_style: JSON.parse(contentKey),
          },
          JSON.parse(customKey),
          withContext,
          JSON.parse(configKey)
        );
        if (cancelled) return;
        INLINE_PREVIEW_CACHE.set(cacheKey, data);
        setPreviewData(data);
      } catch (err) {
        if (cancelled) return;
        setError(getApiErrorMessage(err, "Không thể tải bản xem trước."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, debounceMs);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [
    blockId,
    templateId,
    titleKey,
    contentKey,
    customKey,
    withContext,
    configKey,
    cacheKey,
    debounceMs,
    initialData,
  ]);

  return { previewData, loading, error };
};

/**
 * Gọi API preview-inline (debounce) và render cấu trúc AST đoạn văn/bảng của 1 TemplateBlock.
 */
const BlockInlinePreview = ({
  blockId,
  templateId,
  titleStyle,
  contentStyle,
  customColumns = [],
  columnWidthFormula = null,
  onColumnWidthChange = null,
  debounceMs = 300,
  initialData = null,
  withContext = false,
  blockConfig = undefined,
  interactiveCellAlign = false,
  cellAlignments = {},
  onCellAlignmentChange = null,
  columnsMetadata = null,
  onUpdateColumnLabel = null,
  onResetColumnLabel = null,
}) => {
  const { previewData, loading, error } = useBlockPreview(
    templateId,
    blockId,
    titleStyle,
    contentStyle,
    customColumns,
    debounceMs,
    initialData,
    withContext,
    blockConfig
  );

  if (!blockId || !templateId) {
    return (
      <div className="text-gray-400 text-center py-4 text-sm">
        Chưa chọn block để xem trước.
      </div>
    );
  }

  const isScheduleBlock = Boolean(
    previewData?.code === "teaching_schedule" ||
    previewData?.code === "teaching_sessions" ||
    previewData?.block_code === "teaching_schedule" ||
    blockConfig?.code === "teaching_schedule"
  );

  let renderedElements = previewData?.elements || [];
  if (isScheduleBlock && interactiveCellAlign) {
    let firstTableSeen = false;
    renderedElements = renderedElements.filter((el) => {
      if (firstTableSeen) return false;
      if (el.type === "table") {
        firstTableSeen = true;
        return true;
      }
      return true;
    });
  }

  return (
    <div className="preview-container relative min-h-[120px]">
      {loading && (
        <div className="absolute inset-0 bg-white/70 flex items-center justify-center z-10 rounded">
          <Spin description="Đang tải bản xem trước..." />
        </div>
      )}
      {error && <DangerAlert message={error} className="mb-2" />}
      {previewData && (
        <div className="bg-white border border-gray-200 rounded shadow-sm overflow-x-auto">
          {previewData.context?.prev && (
            <div className="px-4 py-3 bg-gray-50/70 opacity-40 text-gray-500 italic text-sm border-b border-dashed border-gray-300">
              {previewData.context.prev.position}. {previewData.context.prev.name}
            </div>
          )}

          <div
            className="p-4"
            style={{ fontFamily: "'Times New Roman', Times, serif" }}
          >
            {isScheduleBlock && interactiveCellAlign && (
              <WarningAlert
                className="mb-3"
                message="Bảng kế hoạch giảng dạy mẫu (Đại diện ca học)"
                description="Cấu hình căn lề chi tiết từng ô trên bảng này sẽ tự động dùng chung cho tất cả các bảng ca học còn lại (buổi sáng, buổi tối, thực hành)."
              />
            )}
            {renderedElements.map((el, i) => {
              if (el.type === "paragraph") return <ParagraphRenderer key={i} para={el} />;
              if (el.type === "table") {
                return (
                  <TableRenderer
                    key={i}
                    table={el}
                    columnWidthFormula={columnWidthFormula}
                    onColumnWidthChange={onColumnWidthChange}
                    interactiveCellAlign={interactiveCellAlign}
                    cellAlignments={cellAlignments}
                    onCellAlignmentChange={onCellAlignmentChange}
                    columnsMetadata={columnsMetadata}
                    onUpdateColumnLabel={onUpdateColumnLabel}
                    onResetColumnLabel={onResetColumnLabel}
                  />
                );
              }
              return null;
            })}
          </div>

          {previewData.context?.next && (
            <div className="px-4 py-3 bg-gray-50/70 opacity-40 text-gray-500 italic text-sm border-t border-dashed border-gray-300">
              {previewData.context.next.position}. {previewData.context.next.name}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default BlockInlinePreview;
