import React from "react";
import { render, screen } from "@testing-library/react";
import CreditEditor from "../../plugins/Credit/CreditEditor";
import LecturerInfoEditor from "../../plugins/LecturerInfo/LecturerInfoEditor";
import { useSyllabusStore } from "../../store/useSyllabusStore";

describe("Security & XSS Payload Safety", () => {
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

  it("escapes XSS payloads in LecturerInfoEditor without injecting script or img tags", () => {
    const xssPayload = '<script>window.__xss=1</script><img src=x onerror="window.__xss=2" />';
    useSyllabusStore.setState({
      localBlocks: {
        lecturer_info: {
          isDirty: false,
          dirtyFields: [],
          data: {
            code: "lecturer_info",
            reference_data: {
              first_name: xssPayload,
              last_name: "Safe",
              email: "safe@ou.edu.vn",
              faculty: "CNTT",
              room: "P.101",
            },
          },
        },
      },
      labelOverrides: {
        lecturer_info: { col_fullname: xssPayload },
      },
    });

    render(<LecturerInfoEditor item={{ code: "lecturer_info" }} />);

    // eslint-disable-next-line testing-library/no-node-access
    expect(document.scripts.length).toBe(0);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(window.__xss).toBeUndefined();
    expect(screen.getByText(xssPayload)).toBeInTheDocument();
  });

  it("escapes XSS payloads in CreditEditor labelOverrides and custom column values", () => {
    const xssLabel = '<img src=x onerror="alert(1)">';
    const xssVal = "<script>alert('xss')</script>";
    useSyllabusStore.setState({
      localBlocks: {
        credit: {
          isDirty: false,
          dirtyFields: [],
          data: {
            code: "credit",
            reference_data: { number_theory: 2, number_practice: 1, hour_self_study: 45 },
          },
        },
      },
      labelOverrides: {
        credit: { credit_total: xssLabel },
      },
      customColumns: [
        { id: 99, table_code: "credit", column_label: xssLabel, is_active: true },
      ],
      customValues: { 99: xssVal },
    });

    render(<CreditEditor item={{ code: "credit" }} />);

    // eslint-disable-next-line testing-library/no-node-access
    expect(document.scripts.length).toBe(0);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByDisplayValue(xssVal)).toBeInTheDocument();
  });
});
