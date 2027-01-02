import {
  filterBlocksByScope,
  resolveScopeStrategy,
  resolveActionStrategy,
} from "../index";

describe("BulkStyleModal scope & action strategies", () => {
  const mainSections = [
    { id: 10, sub_sections: [{ code: "credit" }] },
    { id: 20, sub_sections: [{ code: "desc" }] },
  ];
  const blocks = [
    { id: 1, code: "credit", block_type: "reference", is_active: true },
    { id: 2, code: "desc", block_type: "text", is_active: true },
    { id: 3, code: "old", block_type: "text", is_active: false },
  ];

  test("filterBlocksByScope filters all, main_section, block_type, and selected", () => {
    expect(filterBlocksByScope(blocks, mainSections, "all")).toHaveLength(2);
    expect(filterBlocksByScope(blocks, mainSections, "main_section", 10)).toEqual([blocks[0]]);
    expect(filterBlocksByScope(blocks, mainSections, "block_type", "text")).toEqual([blocks[1]]);
    expect(filterBlocksByScope(blocks, mainSections, "selected", [2])).toEqual([blocks[1]]);
  });

  test("scope strategies validate required values", () => {
    expect(resolveScopeStrategy("all").validate(null)).toBeNull();
    expect(resolveScopeStrategy("main_section").validate(null)).toBeTruthy();
    expect(resolveScopeStrategy("selected").validate([])).toBeTruthy();
    expect(resolveScopeStrategy("selected").validate([1])).toBeNull();
  });

  test("action strategies validate and build payloads for custom, spacing, and reset", () => {
    const custom = resolveActionStrategy("custom");
    expect(
      custom.validate({
        applyTitle: true,
        applyContent: true,
        titleStyle: {},
        contentStyle: {},
        overwrite: false,
      }),
    ).toBeTruthy();
    const customPayload = custom.buildPayload(
      {
        scope: "all",
        scopeValue: null,
        applyTitle: true,
        applyContent: false,
        titleStyle: { italic: true },
        contentStyle: {},
        paragraphStyle: { alignment: "JUSTIFY" },
        tableOptions: { prevent_row_split: true, repeat_table_header: true },
        overwrite: true,
      },
      false,
    );
    expect(customPayload.title_style).toEqual({
      bold: false,
      italic: true,
      underline: false,
      alignment: "JUSTIFY",
    });
    expect(customPayload.content_style).toEqual({});

    const spacing = resolveActionStrategy("spacing");
    expect(spacing.validate({ spacingStyle: {} })).toBeTruthy();
    expect(
      spacing.buildPayload(
        {
          scope: "all",
          scopeValue: null,
          applyTitle: true,
          applyContent: true,
          spacingStyle: { line_spacing: 1.15 },
          overwrite: false,
        },
        true,
      ),
    ).toMatchObject({ spacing: { line_spacing: 1.15 }, dry_run: true });

    const reset = resolveActionStrategy("reset");
    expect(reset.isDanger).toBe(true);
    expect(
      reset.buildPayload(
        { scope: "all", scopeValue: null, applyTitle: true, applyContent: false },
        false,
      ),
    ).toMatchObject({ reset_default: true, reset_title: true, reset_content: false });
  });
});
