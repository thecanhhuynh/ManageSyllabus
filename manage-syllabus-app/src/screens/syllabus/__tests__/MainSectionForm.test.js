import React from "react";
import { render, act, waitFor } from "@testing-library/react";
import { message } from "antd";
import MainSectionForm from "../MainSectionForm";
import { useSyllabusStore } from "../../../store/useSyllabusStore";
import { authApis } from "../../../config/Apis";
import CustomColumnService from "../../../services/customColumnService";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    "syllabus-detail": (id) => `/syllabuses/${id}/`,
  },
}));

jest.mock("../../../services/customColumnService", () => ({
  __esModule: true,
  default: {
    saveCustomValues: jest.fn(),
  },
}));

jest.mock("../../../components/syllabus_form/SubSectionRenderer", () => () => (
  <div data-testid="mock-subsection-renderer" />
));

const setupStore = (localBlocks, customValues = {}) => {
  useSyllabusStore.setState({
    revision: 1,
    serverSnapshot: {},
    localBlocks,
    customValues,
    conflicts: [],
  });
};

describe("MainSectionForm", () => {
  const mainSection = {
    id: 10,
    name: "Muc 1",
    sub_sections: [{ id: 101, code: "SEC_1", requires_update: true }],
  };

  let mockPatch;

  beforeEach(() => {
    jest.clearAllMocks();
    mockPatch = jest.fn().mockResolvedValue({ status: 200, data: { revision: 2 } });
    authApis.mockReturnValue({ patch: mockPatch });
    CustomColumnService.saveCustomValues.mockResolvedValue({});
    jest.spyOn(message, "warning").mockImplementation(() => {});
    jest.spyOn(message, "error").mockImplementation(() => {});
    jest.spyOn(message, "success").mockImplementation(() => {});
    jest.spyOn(message, "info").mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  it("blocks submit when syllabus is approved", async () => {
    setupStore({});
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} isApproved />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(message.warning).toHaveBeenCalled();
    });
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("skips PATCH request when no dirty blocks exist in current main section", async () => {
    setupStore({
      SEC_OTHER: {
        isDirty: true,
        dirtyFields: ["content"],
        data: { id: 202, code: "SEC_OTHER", main_section_id: 20, content: "Other" },
      },
    });
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(message.info).toHaveBeenCalled();
    });
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("sends only dirty blocks of current main section and saves pending custom values", async () => {
    setupStore(
      {
        SEC_1: {
          isDirty: true,
          dirtyFields: ["content"],
          data: { id: 101, code: "SEC_1", main_section_id: 10, content: "Updated" },
        },
        SEC_2: {
          isDirty: true,
          dirtyFields: ["content"],
          data: { id: 201, code: "SEC_2", main_section_id: 20, content: "Other Tab" },
        },
      },
      { "7_row1": "CustomVal" },
    );

    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);
    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith("/syllabuses/5/", {
        revision: 1,
        main_sections: [{ id: 10, sub_sections: [{ id: 101, content: "Updated" }] }],
      });
    });
    expect(CustomColumnService.saveCustomValues).toHaveBeenCalledWith(5, [
      { column_id: "7", object_id: "row1", value: "CustomVal" },
    ]);
  });

  it("blocks save when assessment total weight is not 100", async () => {
    setupStore({
      assessment_method: {
        isDirty: true,
        dirtyFields: ["reference_data"],
        data: {
          id: 102,
          code: "assessment_method",
          main_section_id: 10,
          reference_data: [{ assessment_methods: [{ weight: 40 }, { weight: 59 }] }],
        },
      },
    });
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(message.error).toHaveBeenCalledWith(expect.stringContaining("100%"));
    });
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("blocks save when assessment has negative or over-100 weight", async () => {
    setupStore({
      assessment_method: {
        isDirty: true,
        dirtyFields: ["reference_data"],
        data: {
          id: 102,
          code: "assessment_method",
          main_section_id: 10,
          reference_data: [{ assessment_methods: [{ weight: -10 }, { weight: 110 }] }],
        },
      },
    });
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(message.error).toHaveBeenCalledWith(expect.stringContaining("0% đến 100%"));
    });
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("blocks save when teaching_sessions has duplicate session_no in same group", async () => {
    setupStore({
      teaching_sessions: {
        isDirty: true,
        dirtyFields: ["reference_data"],
        data: {
          id: 103,
          code: "teaching_sessions",
          main_section_id: 10,
          reference_data: [
            {
              schedule_group: { name: "Ly thuyet" },
              teaching_sessions: [{ session_no: 2 }, { session_no: 2 }],
            },
          ],
        },
      },
    });
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(message.error).toHaveBeenCalledWith(expect.stringContaining("Buổi 2"));
    });
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("allows same session_no across two different schedule groups", async () => {
    setupStore({
      teaching_sessions: {
        isDirty: true,
        dirtyFields: ["reference_data"],
        data: {
          id: 103,
          code: "teaching_sessions",
          main_section_id: 10,
          reference_data: [
            { schedule_group: { name: "Ly thuyet" }, teaching_sessions: [{ session_no: 1 }] },
            { schedule_group: { name: "Thuc hanh" }, teaching_sessions: [{ session_no: 1 }] },
          ],
        },
      },
    });
    const formRef = React.createRef();
    render(<MainSectionForm ref={formRef} syllabusId={5} mainSection={mainSection} />);

    act(() => {
      formRef.current.submit();
    });

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledTimes(1);
    });
  });
});
