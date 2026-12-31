const buildSectionPayload = (sectionStyle, paragraphStyle, overwrite) => {
  const merged = { ...sectionStyle, ...paragraphStyle };
  if (!overwrite) return merged;
  return {
    bold: Boolean(merged.bold),
    italic: Boolean(merged.italic),
    underline: Boolean(merged.underline),
    ...merged,
  };
};

export const BULK_ACTION_STRATEGIES = {
  custom: {
    value: "custom",
    label: "Định dạng phông chữ & bố cục",
    submitLabel: "Áp dụng đồng loạt",
    isDanger: false,
    validate: ({ applyTitle, applyContent, titleStyle, contentStyle, overwrite }) => {
      if (overwrite) return null;
      const hasTitle = applyTitle && Object.keys(titleStyle || {}).length > 0;
      const hasContent = applyContent && Object.keys(contentStyle || {}).length > 0;
      if (!hasTitle && !hasContent) {
        return "Vui lòng chỉnh ít nhất một thuộc tính định dạng trước khi thực hiện.";
      }
      return null;
    },
    buildPayload: (
      {
        scope,
        scopeValue,
        applyTitle,
        applyContent,
        titleStyle,
        contentStyle,
        paragraphStyle,
        tableOptions,
        overwrite,
      },
      dryRun,
    ) => ({
      scope,
      scope_value: scopeValue,
      title_style: applyTitle
        ? buildSectionPayload(titleStyle, paragraphStyle, overwrite)
        : {},
      content_style: applyContent
        ? buildSectionPayload(contentStyle, paragraphStyle, overwrite)
        : {},
      table_options: tableOptions,
      apply_title: applyTitle,
      apply_content: applyContent,
      overwrite,
      replace_section: overwrite,
      dry_run: dryRun,
    }),
    formatSuccess: (count) =>
      `Đã áp dụng định dạng đồng loạt cho ${count} mục con.`,
  },

  spacing: {
    value: "spacing",
    label: "Giãn cách toàn văn bản",
    submitLabel: "Áp dụng đồng loạt",
    isDanger: false,
    validate: ({ spacingStyle }) =>
      Object.keys(spacingStyle || {}).length > 0
        ? null
        : "Vui lòng nhập ít nhất một thông số khoảng cách.",
    buildPayload: (
      { scope, scopeValue, applyTitle, applyContent, spacingStyle, overwrite },
      dryRun,
    ) => {
      if (applyTitle && applyContent) {
        return {
          scope,
          scope_value: scopeValue,
          spacing: spacingStyle,
          overwrite,
          dry_run: dryRun,
        };
      }
      return {
        scope,
        scope_value: scopeValue,
        title_style: applyTitle ? spacingStyle : {},
        content_style: applyContent ? spacingStyle : {},
        overwrite,
        dry_run: dryRun,
      };
    },
    formatSuccess: (count) =>
      `Đã cập nhật giãn cách cho ${count} mục con.`,
  },

  reset: {
    value: "reset",
    label: "Khôi phục về mặc định",
    submitLabel: "Khôi phục mặc định",
    isDanger: true,
    validate: () => null,
    buildPayload: ({ scope, scopeValue, applyTitle, applyContent }, dryRun) => ({
      scope,
      scope_value: scopeValue,
      reset_default: true,
      reset_title: applyTitle,
      reset_content: applyContent,
      dry_run: dryRun,
    }),
    formatSuccess: (count) =>
      `Đã đưa ${count} mục con về định dạng mặc định.`,
  },
};

export const BULK_ACTION_LIST = Object.values(BULK_ACTION_STRATEGIES);

export const resolveActionStrategy = (actionMode) =>
  BULK_ACTION_STRATEGIES[actionMode] || BULK_ACTION_STRATEGIES.custom;
