import { useSyllabusStore } from "../useSyllabusStore";

const buildMainSections = () => [
  {
    id: 10,
    name: "Thong tin chung",
    sub_sections: [
      { id: 101, code: "SEC_TEXT", name: "Mo ta", position: 1, content: "Initial" },
      { id: 102, code: "credit", name: "Tin chi", position: 2, reference_data: { number_theory: 2, number_practice: 1 } },
    ],
  },
  {
    id: 20,
    name: "Noi dung",
    sub_sections: [
      { id: 201, code: "SEC_NOTE", name: "Ghi chu", position: 1, content: "Note 1" },
    ],
  },
];

describe("useSyllabusStore", () => {
  beforeEach(() => {
    useSyllabusStore.setState({
      revision: 0,
      serverSnapshot: {},
      localBlocks: {},
      conflicts: [],
      labelOverrides: {},
      teachingActivityTypes: [],
      customColumns: [],
      customValues: {},
      currentSyllabus: null,
    });
  });

  it("initializes serverSnapshot and localBlocks across multiple main sections", () => {
    useSyllabusStore.getState().initData(1, buildMainSections());

    const state = useSyllabusStore.getState();
    expect(state.revision).toBe(1);
    expect(Object.keys(state.localBlocks)).toEqual(["SEC_TEXT", "credit", "SEC_NOTE"]);
    expect(state.localBlocks.SEC_TEXT.data.main_section_id).toBe(10);
    expect(state.localBlocks.SEC_NOTE.data.main_section_id).toBe(20);
    expect(state.localBlocks.SEC_TEXT.isDirty).toBe(false);
  });

  it("marks block dirty on change and resets dirty when reverted to snapshot", () => {
    useSyllabusStore.getState().initData(1, buildMainSections());

    useSyllabusStore.getState().updateLocalBlock("SEC_TEXT", { content: "Edited" });
    expect(useSyllabusStore.getState().localBlocks.SEC_TEXT.isDirty).toBe(true);
    expect(useSyllabusStore.getState().localBlocks.SEC_TEXT.dirtyFields).toContain("content");

    useSyllabusStore.getState().updateLocalBlock("SEC_TEXT", { content: "Initial" });
    expect(useSyllabusStore.getState().localBlocks.SEC_TEXT.isDirty).toBe(false);
    expect(useSyllabusStore.getState().localBlocks.SEC_TEXT.dirtyFields).toEqual([]);
  });

  it("marks only saved section codes as clean while keeping other sections dirty", () => {
    useSyllabusStore.getState().initData(1, buildMainSections());
    useSyllabusStore.getState().updateLocalBlock("SEC_TEXT", { content: "Edited 1" });
    useSyllabusStore.getState().updateLocalBlock("SEC_NOTE", { content: "Edited 2" });

    useSyllabusStore.getState().markSaved(2, ["SEC_TEXT"]);

    const state = useSyllabusStore.getState();
    expect(state.revision).toBe(2);
    expect(state.localBlocks.SEC_TEXT.isDirty).toBe(false);
    expect(state.localBlocks.SEC_NOTE.isDirty).toBe(true);
  });

  it("preserves dirty blocks and syncs clean, added, and removed blocks on mergeTemplateSync", () => {
    useSyllabusStore.getState().initData(1, buildMainSections());
    useSyllabusStore.getState().updateLocalBlock("SEC_TEXT", { content: "Unsaved Draft" });

    const updatedSections = [
      {
        id: 10,
        name: "Thong tin chung",
        sub_sections: [
          { id: 101, code: "SEC_TEXT", name: "Mo ta moi", position: 5, content: "Server Text" },
          { id: 102, code: "credit", name: "Tin chi", position: 2, reference_data: { number_theory: 3, number_practice: 0 } },
          { id: 103, code: "SEC_NEW", name: "Muc moi", position: 3, content: "" },
        ],
      },
    ];

    useSyllabusStore.getState().mergeTemplateSync(3, updatedSections);

    const state = useSyllabusStore.getState();
    expect(state.revision).toBe(3);
    expect(state.localBlocks.SEC_TEXT.isDirty).toBe(true);
    expect(state.localBlocks.SEC_TEXT.data.content).toBe("Unsaved Draft");
    expect(state.localBlocks.SEC_TEXT.data.name).toBe("Mo ta moi");
    expect(state.localBlocks.SEC_TEXT.data.position).toBe(5);
    expect(state.localBlocks.credit.data.reference_data.number_theory).toBe(3);
    expect(state.localBlocks.SEC_NEW).toBeDefined();
    expect(state.localBlocks.SEC_NOTE).toBeUndefined();
  });

  it("updates customValues per composite key without overwriting existing keys", () => {
    useSyllabusStore.getState().setCustomValues({ "1_row1": "A" });
    useSyllabusStore.getState().updateCustomValue("1_row2", "B");

    expect(useSyllabusStore.getState().customValues).toEqual({
      "1_row1": "A",
      "1_row2": "B",
    });
  });
});
