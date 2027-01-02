import React, {useEffect, useMemo} from "react";
import {Form, Select, Tag} from "antd";
import UpdateRequireWrapper from "../../components/wrapper/UpdateRequireWrapper";
import {useSyllabusStore} from "../../store/useSyllabusStore";

const EMPTY_ARRAY = [];

const renderSelectionTag = ({label, closable, onClose}) => (
  <Tag
    closable={closable}
    onClose={onClose}
    className="inline-flex items-center px-2.5 py-0.5 mr-1.5 my-0.5 text-[13px] font-medium rounded-md border border-[#93c5fd] bg-[#eff6ff] text-[#1890ff]"
  >
    {label}
  </Tag>
);

export const buildMergedOptions = (dictOptions, selectedValues, fallbackValues) => {
  const existingIds = new Set(dictOptions.map((opt) => opt.value));
  const extras = [];
  const candidates = [...(selectedValues || []), ...(fallbackValues || [])];

  candidates.forEach((entry) => {
    if (!entry || typeof entry !== "object" || entry.id == null) return;
    if (existingIds.has(entry.id) || !entry.name_value) return;
    existingIds.add(entry.id);
    extras.push({value: entry.id, label: entry.name_value});
  });

  if (extras.length === 0) return dictOptions;
  return [...dictOptions, ...extras];
};

const SelectionEditor = ({item, basePath}) => {
  const selectionDictionary = useSyllabusStore(
    (state) => state.selectionDictionary,
  );
  const isDictLoading = useSyllabusStore(
    (state) => state.isSelectionDictLoading,
  );
  const isDictLoaded = useSyllabusStore((state) => state.isSelectionDictLoaded);
  const fetchSelectionDictionary = useSyllabusStore(
    (state) => state.fetchSelectionDictionary,
  );

  useEffect(() => {
    if (!isDictLoaded) {
      fetchSelectionDictionary();
    }
  }, [isDictLoaded, fetchSelectionDictionary]);

  const dictOptions =
    selectionDictionary[item.attribute_group_id] || EMPTY_ARRAY;

  const selectedValues = useSyllabusStore(
    (state) => state.localBlocks[item.code]?.data?.selected_values || EMPTY_ARRAY,
  );
  const requiresUpdate = useSyllabusStore(
    (state) =>
      Boolean(
        state.localBlocks[item.code]?.data?.requires_update ??
          item.requires_update,
      ),
  );

  const optionsForThisSelect = useMemo(
    () => buildMergedOptions(dictOptions, selectedValues, item.selected_values),
    [dictOptions, selectedValues, item.selected_values],
  );

  const labelById = useMemo(
    () => new Map(optionsForThisSelect.map((opt) => [opt.value, opt.label])),
    [optionsForThisSelect],
  );

  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);
  const currentVal = Array.isArray(selectedValues)
    ? selectedValues.map((v) => (typeof v === "object" ? v.id : v))
    : EMPTY_ARRAY;

  const formatSelectedEntries = (selectedIds) =>
    (selectedIds || []).map((id) => {
      const label = labelById.get(id);
      return label ? {id, name_value: label} : {id};
    });

  const handleChange = (selectedIds) => {
    updateLocalBlock(item.code, {
      selected_values: formatSelectedEntries(selectedIds),
    });
  };

  return (
    <UpdateRequireWrapper isRequired={requiresUpdate}>
      <Form.Item
        name={[...basePath, "selected_values"]}
        style={{marginBottom: 0}}
        getValueProps={(valueArray) => ({
          value: Array.isArray(valueArray)
            ? valueArray.map((v) => (typeof v === "object" ? v.id : v))
            : [],
        })}
        getValueFromEvent={formatSelectedEntries}
      >
        <Select
          mode="multiple"
          maxTagCount="responsive"
          tagRender={renderSelectionTag}
          placeholder={item.place_holder || "Vui lòng chọn..."}
          style={{width: "100%"}}
          options={optionsForThisSelect}
          loading={isDictLoading}
          size="large"
          className="rounded-lg-select"
          required
          value={currentVal}
          onChange={handleChange}
        />
      </Form.Item>
    </UpdateRequireWrapper>
  );
};

export default SelectionEditor;
