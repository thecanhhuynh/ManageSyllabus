import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { getPlugin } from "../Registry";
import CreditEditor from "../Credit/CreditEditor";
import LecturerInfoEditor from "../LecturerInfo/LecturerInfoEditor";
import { useSyllabusStore } from "../../store/useSyllabusStore";

describe("Reference Plugins Registry & Editors", () => {
  beforeEach(() => {
    useSyllabusStore.setState({
      revision: 1,
      serverSnapshot: {},
      localBlocks: {},
      labelOverrides: {},
      customColumns: [],
      customValues: {},
      conflicts: [],
    });
  });

  it("resolves all 8 reference codes and 3 custom types via Registry.getPlugin", () => {
    const referenceCodes = [
      "credit",
      "lecturer_info",
      "requirement_subject",
      "objective_outcomes",
      "course_learning_outcomes",
      "assessment_method",
      "learning_material",
      "teaching_sessions",
    ];
    referenceCodes.forEach((code) => {
      const plugin = getPlugin("reference", code);
      expect(plugin).not.toBeNull();
      expect(plugin.Editor).toBeTruthy();
    });

    ["text", "selection", "table"].forEach((type) => {
      const plugin = getPlugin(type, "CUSTOM_CODE");
      expect(plugin).not.toBeNull();
      expect(plugin.Editor).toBeTruthy();
    });

    expect(getPlugin("unknown", "unknown")).toBeNull();
  });

  it("renders CreditEditor with computed credit_total, labelOverrides, and custom column", () => {
    useSyllabusStore.setState({
      localBlocks: {
        credit: {
          isDirty: false,
          dirtyFields: [],
          data: {
            code: "credit",
            reference_data: {
              number_theory: 3,
              number_practice: 1,
              hour_self_study: 90,
            },
          },
        },
      },
      labelOverrides: {
        credit: { credit_total: "Tong so TC Override" },
      },
      customColumns: [
        { id: 11, table_code: "credit", column_label: "Ghi chu TC", is_active: true },
      ],
      customValues: { 11: "Note TC" },
    });

    render(<CreditEditor item={{ code: "credit" }} />);

    expect(screen.getByText("Tong so TC Override")).toBeInTheDocument();
    expect(screen.getByDisplayValue("4")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Note TC")).toBeInTheDocument();
  });

  it("renders LecturerInfoEditor with 5 readOnly fields, labelOverrides, and editable custom column", () => {
    useSyllabusStore.setState({
      localBlocks: {
        lecturer_info: {
          isDirty: false,
          dirtyFields: [],
          data: {
            code: "lecturer_info",
            reference_data: {
              first_name: "Nguyen Van",
              last_name: "A",
              email: "a@ou.edu.vn",
              faculty: "CNTT",
              room: "P.202",
            },
          },
        },
      },
      labelOverrides: {
        lecturer_info: { col_email: "Email Giảng viên" },
      },
      customColumns: [
        { id: 22, table_code: "lecturer_info", label: "Gio tiep SV", is_active: true },
      ],
      customValues: { 22: "Thu 2" },
    });

    render(<LecturerInfoEditor item={{ code: "lecturer_info" }} />);

    expect(screen.getByText("Email Giảng viên")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Nguyen Van")).toHaveAttribute("readonly");
    expect(screen.getByDisplayValue("a@ou.edu.vn")).toHaveAttribute("readonly");
    expect(screen.getByDisplayValue("P.202")).toHaveAttribute("readonly");

    const customInput = screen.getByDisplayValue("Thu 2");
    fireEvent.change(customInput, { target: { value: "Thu 4" } });
    expect(useSyllabusStore.getState().customValues[22]).toBe("Thu 4");
  });
});
