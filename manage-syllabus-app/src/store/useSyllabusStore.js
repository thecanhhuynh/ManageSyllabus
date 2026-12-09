import {create} from "zustand";
import {cloneDeep, isEqual, merge, mergeWith} from "lodash";
import {authApis, endpoints} from "../config/Apis";

/**
 * Zustand store quản lý trạng thái chỉnh sửa đề cương, snapshot từ server,
 * thay đổi cục bộ (dirty tracking) và phát hiện xung đột đồng bộ.
 */
export const useSyllabusStore = create((set, get) => ({
  revision: 0,
  serverSnapshot: {},
  localBlocks: {},
  conflicts: [],
  labelOverrides: {},
  teachingActivityTypes: [],
  customColumns: [],
  customValues: {},
  currentSyllabus: null,
  selectionDictionary: {},
  isSelectionDictLoading: false,
  isSelectionDictLoaded: false,

  setCurrentSyllabus: (s) => set({ currentSyllabus: s || null }),
  setLabelOverrides: (overrides) => set({ labelOverrides: overrides || {} }),
  setTeachingActivityTypes: (types) =>
    set({ teachingActivityTypes: Array.isArray(types) ? types : [] }),
  setCustomColumns: (columns) => set({ customColumns: columns || [] }),
  setCustomValues: (values) => set({ customValues: values || {} }),
  updateCustomValue: (columnId, val) =>
    set((state) => ({
      customValues: { ...state.customValues, [columnId]: val },
    })),

  /**
   * Tải lười (lazy load) danh mục lựa chọn theo nhóm thuộc tính, chống gọi trùng lặp
   * và hỗ trợ làm mới cưỡng bức khi danh mục thay đổi.
   */
  fetchSelectionDictionary: async (force = false) => {
    const { isSelectionDictLoaded, isSelectionDictLoading } = get();
    if (!force && (isSelectionDictLoaded || isSelectionDictLoading)) {
      return;
    }
    set({ isSelectionDictLoading: true });
    try {
      const res = await authApis().get(endpoints["attribute-groups"]);
      const rawList = Array.isArray(res.data)
        ? res.data
        : res.data?.results || [];
      const dictionary = rawList.reduce((acc, group) => {
        acc[group.id] = (group.attribute_values || []).map((val) => ({
          label: val.name_value,
          value: val.id,
        }));
        return acc;
      }, {});
      set({
        selectionDictionary: dictionary,
        isSelectionDictLoaded: true,
        isSelectionDictLoading: false,
      });
    } catch (error) {
      console.error("Lỗi tải danh mục lựa chọn:", error);
      set({ isSelectionDictLoading: false });
    }
  },

  invalidateSelectionDictionary: () =>
    set({ isSelectionDictLoaded: false }),

  resetSelectionDictionary: () =>
    set({
      selectionDictionary: {},
      isSelectionDictLoaded: false,
      isSelectionDictLoading: false,
    }),

  /**
   * Khởi tạo snapshot server và dữ liệu block cục bộ từ danh sách các mục chính của đề cương.
   *
   * @param {number} serverRevision - Phiên bản revision hiện tại từ server.
   * @param {Array<Object>} mainSections - Danh sách mục chính chứa các sub_sections.
   */
  initData: (serverRevision, mainSections) => {
    const snapshots = {};
    const locals = {};

    mainSections.forEach((mainSec) => {
      mainSec.sub_sections.forEach((sub) => {
        const blockData = {...sub, main_section_id: mainSec.id};

        snapshots[sub.code] = cloneDeep(blockData);
        locals[sub.code] = {
          data: cloneDeep(blockData),
          isDirty: false,
          dirtyFields: [],
        };
      });
    });

    set({
      revision: serverRevision,
      serverSnapshot: snapshots,
      localBlocks: locals,
      conflicts: [],
    });
  },

  /**
   * Đồng bộ cấu trúc đề cương mới từ template, giữ lại các chỉnh sửa cục bộ
   * trên block đang dirty và loại bỏ block không còn tồn tại.
   *
   * @param {number} serverRevision - Revision mới từ server.
   * @param {Array<Object>} mainSections - Danh sách mục chính sau khi đồng bộ template.
   */
  mergeTemplateSync: (serverRevision, mainSections) => {
    set((state) => {
      const nextSnapshots = { ...state.serverSnapshot };
      const nextLocalBlocks = { ...state.localBlocks };
      const validCodes = new Set();

      mainSections.forEach((mainSec) => {
        mainSec.sub_sections.forEach((sub) => {
          const code = sub.code;
          validCodes.add(code);
          const blockData = { ...sub, main_section_id: mainSec.id };
          nextSnapshots[code] = cloneDeep(blockData);

          const existingLocal = state.localBlocks[code];
          if (!existingLocal) {
            nextLocalBlocks[code] = {
              data: cloneDeep(blockData),
              isDirty: false,
              dirtyFields: [],
            };
            return;
          }

          if (existingLocal.isDirty) {
            nextLocalBlocks[code] = {
              ...existingLocal,
              data: {
                ...existingLocal.data,
                position: sub.position,
                name: sub.name,
                place_holder: sub.place_holder,
                main_section_id: mainSec.id,
              },
            };
            return;
          }

          nextLocalBlocks[code] = {
            data: cloneDeep(blockData),
            isDirty: false,
            dirtyFields: [],
          };
        });
      });

      Object.keys(nextLocalBlocks).forEach((code) => {
        if (validCodes.has(code)) return;
        delete nextLocalBlocks[code];
        delete nextSnapshots[code];
      });

      return {
        revision: serverRevision,
        serverSnapshot: nextSnapshots,
        localBlocks: nextLocalBlocks,
      };
    });
  },

  /**
   * Cập nhật các trường đã sửa của một block cục bộ và tính toán lại danh sách dirtyFields
   * bằng cách so sánh với snapshot gốc từ server.
   *
   * @param {string} code - Mã định danh của sub-section block.
   * @param {Object} changedFields - Đối tượng chứa các trường vừa thay đổi.
   */
  updateLocalBlock: (code, changedFields) => {
    set((state) => {
      const existingLocal = state.localBlocks[code];
      if (!existingLocal) return state;

      const customizer = (objValue, srcValue) => {
        if (Array.isArray(srcValue)) {
          return srcValue;
        }
      };

      const newData = mergeWith(
        cloneDeep(existingLocal.data),
        changedFields,
        customizer,
      );

      const currentDirtyFields = Object.keys(changedFields).filter((key) => {
        const newValue = newData[key];
        const originalValue = state.serverSnapshot[code]?.[key];
        return !isEqual(newValue, originalValue);
      });

      const isStillDirty = currentDirtyFields.length > 0;

      return {
        localBlocks: {
          ...state.localBlocks,
          [code]: {
            ...existingLocal,
            data: newData,
            isDirty: isStillDirty,
            dirtyFields: isStillDirty
              ? Array.from(
                  new Set([
                    ...existingLocal.dirtyFields,
                    ...currentDirtyFields,
                  ]),
                )
              : [],
          },
        },
      };
    });
  },

  /**
   * Áp dụng dữ liệu cập nhật từ server: ghi đè nếu block chưa sửa, trộn tự động
   * nếu khác trường đang sửa, hoặc đánh dấu xung đột nếu trùng trường.
   *
   * @param {number} newRevision - Revision mới nhận từ server.
   * @param {Array<Object>} changedServerBlocks - Danh sách block có thay đổi từ server.
   */
  applyServerUpdate: (newRevision, changedServerBlocks) => {
    const state = get();
    const nextLocalBlocks = cloneDeep(state.localBlocks);
    const nextServerSnapshot = cloneDeep(state.serverSnapshot);
    const newConflicts = [...state.conflicts];

    changedServerBlocks.forEach((serverBlock) => {
      const code = serverBlock.code;
      const localBlock = state.localBlocks[code];

      nextServerSnapshot[code] = cloneDeep(serverBlock);

      if (!localBlock || !localBlock.isDirty) {
        nextLocalBlocks[code] = {
          data: cloneDeep(serverBlock),
          isDirty: false,
          dirtyFields: [],
        };
      } else {
        const serverChangedKeys = Object.keys(serverBlock).filter(
          (key) =>
            JSON.stringify(serverBlock[key]) !==
            JSON.stringify(state.serverSnapshot[code][key]),
        );

        const intersection = serverChangedKeys.filter((key) =>
          localBlock.dirtyFields.includes(key),
        );

        if (intersection.length === 0) {
          nextLocalBlocks[code].data = merge(
            cloneDeep(serverBlock),
            localBlock.data,
          );
        } else {
          if (!newConflicts.includes(code)) {
            newConflicts.push(code);
          }
        }
      }
    });

    set({
      revision: newRevision,
      serverSnapshot: nextServerSnapshot,
      localBlocks: nextLocalBlocks,
      conflicts: newConflicts,
    });
  },

  /**
   * Đánh dấu các block đã lưu thành công, đồng bộ lại serverSnapshot và xóa xung đột tương ứng.
   *
   * @param {number} newRevision - Revision sau khi lưu.
   * @param {Array<string>} [savedCodes=[]] - Danh sách mã block vừa lưu; mặc định làm sạch toàn bộ.
   */
  markSaved: (newRevision, savedCodes = []) => {
    set((state) => {
      const nextLocalBlocks = {...state.localBlocks};
      const nextServerSnapshot = {...state.serverSnapshot};
      let nextConflicts = [...state.conflicts];

      const codesToClean =
        savedCodes.length > 0 ? savedCodes : Object.keys(state.localBlocks);

      codesToClean.forEach((code) => {
        if (nextLocalBlocks[code]) {
          nextLocalBlocks[code].isDirty = false;
          nextLocalBlocks[code].dirtyFields = [];
          if (nextLocalBlocks[code].data) {
            nextLocalBlocks[code].data.requires_update = false;
          }
          nextServerSnapshot[code] = cloneDeep(nextLocalBlocks[code].data);
        }
        nextConflicts = nextConflicts.filter((c) => c !== code);
      });

      return {
        revision: newRevision ?? state.revision,
        serverSnapshot: nextServerSnapshot,
        localBlocks: nextLocalBlocks,
        conflicts: nextConflicts,
      };
    });
  },
}));
