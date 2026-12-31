import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { renderHook } from "@testing-library/react";
import {
  useCustomColumns,
  CustomColumnField,
  buildCustomValueKey,
  resolveCustomFieldValue,
} from "../index";
import { useSyllabusStore } from "../../../store/useSyllabusStore";

describe("plugins/custom_columns package", () => {
  beforeEach(() => {
    useSyllabusStore.setState({
      customColumns: [
        { id: 1, table_code: "credit", column_label: "Ghi chú", column_type: "text", is_active: true },
        { id: 2, table_code: "credit", column_label: "Ẩn", column_type: "text", is_active: false },
        { id: 3, table_code: "lecturer_info", column_label: "Giờ tiếp", column_type: "text", is_active: true },
      ],
      customValues: { "1_row1": "Scoped", 1: "Base" },
    });
  });

  test("useCustomColumns filters active columns by tableCode and resolves scoped values", () => {
    const { result } = renderHook(() => useCustomColumns("credit"));
    expect(result.current.columns).toHaveLength(1);
    expect(result.current.columns[0].id).toBe(1);

    expect(buildCustomValueKey(1, "row1")).toBe("1_row1");
    expect(buildCustomValueKey(1)).toBe(1);
    expect(resolveCustomFieldValue(result.current.customValues, { id: 1 }, "row1")).toBe("Scoped");
    expect(resolveCustomFieldValue(result.current.customValues, { id: 1 }, "row2")).toBe("Base");
    expect(
      resolveCustomFieldValue(result.current.customValues, { id: 9, default_value: "Def" }, "row1"),
    ).toBe("Def");
  });

  test("CustomColumnField dispatches text, numeric, and date strategies", () => {
    const onChange = jest.fn();
    const { rerender } = render(
      <CustomColumnField
        column={{ column_label: "Ghi chú", column_type: "text" }}
        value="Ban đầu"
        onChange={onChange}
      />,
    );
    fireEvent.change(screen.getByDisplayValue("Ban đầu"), { target: { value: "Mới" } });
    expect(onChange).toHaveBeenCalledWith("Mới");

    rerender(
      <CustomColumnField
        column={{ column_label: "Số giờ", column_type: "int" }}
        value={5}
        onChange={onChange}
      />,
    );
    expect(screen.getByRole("spinbutton")).toHaveValue("5");

    rerender(
      <CustomColumnField
        column={{ column_label: "Hạn nộp", column_type: "date" }}
        value="2026-05-01"
        onChange={onChange}
      />,
    );
    expect(screen.getByDisplayValue("2026-05-01")).toHaveAttribute("type", "date");
  });
});
