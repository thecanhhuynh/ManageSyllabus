import React from "react";
import { render, waitFor, act } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import cookies from "react-cookies";
import SyllabusEdit from "../SyllabusEdit";
import { MyUserContext } from "../../../config/contexts/MyContext";
import { NotificationProvider } from "../../../config/contexts/NotificationContext";
import { authApis } from "../../../config/Apis";
import CustomColumnService from "../../../services/customColumnService";
import NotificationService from "../../../services/notificationService";
import { useSyllabusStore } from "../../../store/useSyllabusStore";

jest.mock("../../../services/notificationService", () => ({
  __esModule: true,
  default: {
    getNotifications: jest.fn().mockResolvedValue({ results: [], unread_count: 0, next: null }),
    markAsRead: jest.fn().mockResolvedValue({}),
    markAllAsRead: jest.fn().mockResolvedValue({}),
  },
}));

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  endpoints: {
    "syllabus-detail": (id) => `/syllabuses/${id}/`,
    "sse/sync-stream/": "/sse/sync-stream/",
    "export-docx": (id) => `/export-syllabus/${id}/`,
  },
}));

jest.mock("../../../services/customColumnService", () => ({
  __esModule: true,
  default: {
    getCustomColumns: jest.fn().mockResolvedValue([]),
    getCustomValues: jest.fn().mockResolvedValue([]),
  },
}));

jest.mock("../MainSectionForm", () => () => <div data-testid="mock-main-section" />);

class MockEventSource {
  static instances = [];
  constructor(url) {
    this.url = url;
    this.onmessage = null;
    this.close = jest.fn();
    MockEventSource.instances.push(this);
  }
}

describe("SyllabusEdit SSE Observer", () => {
  const mockUser = { id: 1, user_role: "lecturer", lecturer: { id: 10, is_leader: false } };

  beforeEach(() => {
    jest.clearAllMocks();
    MockEventSource.instances = [];
    global.EventSource = MockEventSource;
    jest.spyOn(cookies, "load").mockReturnValue("mock-jwt-token");
    CustomColumnService.getCustomColumns.mockResolvedValue([]);
    CustomColumnService.getCustomValues.mockResolvedValue([]);
    NotificationService.getNotifications.mockResolvedValue({
      results: [],
      unread_count: 0,
      next: null,
    });
    authApis.mockReturnValue({
      get: jest.fn().mockResolvedValue({
        status: 200,
        data: {
          id: 50,
          name: "De cuong Test",
          revision: 1,
          status: "Draft",
          template: { id: 99, name: "Mau 99" },
          lecturer: { id: 10, user: { id: 1 } },
          label_overrides: { credit: { credit_total: "Old Label" } },
          main_sections: [
            {
              id: 1,
              name: "Muc 1",
              sub_sections: [{ id: 10, code: "SEC_1", content: "Original" }],
            },
          ],
        },
      }),
    });
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  const renderPage = () =>
    render(
      <MyUserContext.Provider value={[mockUser, jest.fn()]}>
        <NotificationProvider userOverride={mockUser}>
          <MemoryRouter initialEntries={["/syllabuses/50"]}>
            <Routes>
              <Route path="/syllabuses/:syllabusId" element={<SyllabusEdit />} />
            </Routes>
          </MemoryRouter>
        </NotificationProvider>
      </MyUserContext.Provider>,
    );

  it("updates labelOverrides on matching style_updated without wiping unsaved edits", async () => {
    renderPage();

    await waitFor(() => {
      expect(useSyllabusStore.getState().currentSyllabus?.id).toBe(50);
    });
    useSyllabusStore.getState().updateLocalBlock("SEC_1", { content: "Typing..." });

    const es = MockEventSource.instances[0];
    act(() => {
      es.onmessage({
        data: JSON.stringify({
          action: "style_updated",
          template_id: 99,
          label_overrides: { credit: { credit_total: "New Label" } },
        }),
      });
    });

    expect(useSyllabusStore.getState().labelOverrides).toEqual({
      credit: { credit_total: "New Label" },
    });
    expect(useSyllabusStore.getState().localBlocks.SEC_1.data.content).toBe("Typing...");
    expect(useSyllabusStore.getState().localBlocks.SEC_1.isDirty).toBe(true);
  });

  it("ignores style_updated events for a different template_id", async () => {
    renderPage();

    await waitFor(() => {
      expect(useSyllabusStore.getState().currentSyllabus?.id).toBe(50);
    });

    const es = MockEventSource.instances[0];
    act(() => {
      es.onmessage({
        data: JSON.stringify({
          action: "style_updated",
          template_id: 777,
          label_overrides: { credit: { credit_total: "Wrong Template" } },
        }),
      });
    });

    expect(useSyllabusStore.getState().labelOverrides).toEqual({
      credit: { credit_total: "Old Label" },
    });
  });

  it("closes EventSource connection on unmount", async () => {
    const { unmount } = renderPage();

    await waitFor(() => {
      expect(MockEventSource.instances.length).toBe(1);
    });
    const es = MockEventSource.instances[0];
    unmount();

    expect(es.close).toHaveBeenCalledTimes(1);
  });
});
