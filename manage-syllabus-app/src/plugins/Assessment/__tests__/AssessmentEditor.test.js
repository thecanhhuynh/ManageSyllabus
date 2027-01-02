import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AssessmentEditor, {
  formatVietnameseAssessmentLabel,
} from "../AssessmentEditor";
import { useSyllabusStore } from "../../../store/useSyllabusStore";
import { authApis } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    "type-assessments": "/type-assessments/",
  },
}));

describe("AssessmentEditor", () => {
  beforeEach(() => {
    useSyllabusStore.setState({
      revision: 1,
      serverSnapshot: {},
      localBlocks: {
        assessment_method: {
          isDirty: false,
          dirtyFields: [],
          data: { code: "assessment_method", reference_data: [] },
        },
      },
      labelOverrides: {
        assessment_method: {
          col_method: "Bài đánh giá Assessment methods",
          col_time: "Thời điểm/Assessment time",
          col_weight: "Tỷ lệ/Weight %",
        },
      },
      customColumns: [],
      customValues: {},
      conflicts: [],
    });
  });

  afterEach(() => {
    jest.clearAllMocks();
  });

  test("formatVietnameseAssessmentLabel strips bilingual English suffixes cleanly", () => {
    expect(
      formatVietnameseAssessmentLabel("Bài đánh giá Assessment methods", "Bài đánh giá"),
    ).toBe("Bài đánh giá");
    expect(
      formatVietnameseAssessmentLabel("Thời điểm/Assessment time", "Thời điểm"),
    ).toBe("Thời điểm");
    expect(
      formatVietnameseAssessmentLabel("Tỷ lệ/Weight %", "Tỷ lệ (%)"),
    ).toBe("Tỷ lệ");
    expect(
      formatVietnameseAssessmentLabel("Đánh giá quá trình (Formative)", "Thành phần"),
    ).toBe("Đánh giá quá trình");
  });

  test("allows adding assessment groups when reference_data is empty and renders pure Vietnamese headers", async () => {
    authApis.mockReturnValue({
      get: jest.fn().mockResolvedValue({
        data: [
          { id: 1, name: "Đánh giá quá trình (Formative)" },
          { id: 3, name: "Đánh giá cuối kỳ (Summative)" },
        ],
      }),
    });

    render(<AssessmentEditor item={{ code: "assessment_method" }} />);

    expect(screen.getByText("Bài đánh giá")).toBeInTheDocument();
    expect(screen.getByText("Thời điểm")).toBeInTheDocument();
    expect(screen.queryByText(/Assessment methods/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Weight/i)).not.toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Đánh giá quá trình")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Đánh giá quá trình").closest("button"));

    await waitFor(() => {
      const updated =
        useSyllabusStore.getState().localBlocks.assessment_method.data
          .reference_data;
      expect(updated).toHaveLength(1);
      expect(updated[0].type_assessment.id).toBe(1);
      expect(updated[0].assessment_methods).toHaveLength(1);
    });
  });
});
