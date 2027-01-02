import React from "react";
import { render } from "@testing-library/react";
import { Form } from "antd";
import SelectionEditor, { buildMergedOptions } from "../SelectionEditor";
import { useSyllabusStore } from "../../../store/useSyllabusStore";

describe("SelectionEditor first-render label fallback", () => {
  test("buildMergedOptions injects name_value fallback when dictionary is empty or missing IDs", () => {
    const merged = buildMergedOptions(
      [{ value: 301, label: "Tiếng Việt" }],
      [
        { id: 301, name_value: "Tiếng Việt" },
        { id: 202, name_value: "Kiến thức cơ sở khối ngành" },
      ],
      [{ id: 302, name_value: "Tiếng Anh" }]
    );

    expect(merged).toEqual([
      { value: 301, label: "Tiếng Việt" },
      { value: 202, label: "Kiến thức cơ sở khối ngành" },
      { value: 302, label: "Tiếng Anh" },
    ]);
  });

  test("renders SelectionEditor cleanly without crashing when dictionary is empty", () => {
    useSyllabusStore.setState({
      selectionDictionary: {},
      isSelectionDictLoaded: true,
      isSelectionDictLoading: false,
      localBlocks: {
        language: {
          data: {
            code: "language",
            attribute_group_id: 3,
            selected_values: [{ id: 301, name_value: "Tiếng Việt" }],
          },
          isDirty: false,
          dirtyFields: [],
        },
      },
    });

    const item = {
      code: "language",
      attribute_group_id: 3,
      selected_values: [{ id: 301, name_value: "Tiếng Việt" }],
    };

    const { container } = render(
      <Form initialValues={{ sub_sections: [item] }}>
        <SelectionEditor item={item} basePath={["sub_sections", 0]} />
      </Form>
    );

    expect(container.querySelector(".ant-select")).toBeInTheDocument();
  });
});
