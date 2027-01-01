import React from "react";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import NotificationBell from "../NotificationBell";
import NotificationService from "../../../services/notificationService";

const mockNavigate = jest.fn();

jest.mock("react-router-dom", () => ({
  ...jest.requireActual("react-router-dom"),
  useNavigate: () => mockNavigate,
}));

jest.mock("../../../services/notificationService", () => ({
  __esModule: true,
  default: {
    getNotifications: jest.fn(),
    markAsRead: jest.fn(),
    markAllAsRead: jest.fn(),
  },
}));

describe("NotificationBell", () => {
  beforeEach(() => {
    jest.useFakeTimers();
    NotificationService.getNotifications.mockReset();
    NotificationService.markAsRead.mockReset();
    NotificationService.markAllAsRead.mockReset();
    mockNavigate.mockReset();
  });

  afterEach(() => {
    jest.runOnlyPendingTimers();
    jest.useRealTimers();
  });

  test("loads page 1, debounces infinite scroll to page 2, and redirects on item click", async () => {
    const page1Payload = {
      count: 2,
      next: "/notifications/?page=2&page_size=10",
      previous: null,
      unread_count: 2,
      results: [
        {
          id: 20,
          message: "Đề cương mới nhất",
          redirect_url: "/syllabuses/20",
          is_read: false,
          created_at: new Date().toISOString(),
        },
      ],
    };
    NotificationService.getNotifications
      .mockResolvedValueOnce(page1Payload)
      .mockResolvedValueOnce(page1Payload)
      .mockResolvedValueOnce({
        count: 2,
        next: null,
        previous: "/notifications/?page=1&page_size=10",
        unread_count: 2,
        results: [
          {
            id: 19,
            message: "Đề cương trang 2",
            redirect_url: "/syllabuses/19",
            is_read: false,
            created_at: new Date().toISOString(),
          },
        ],
      });
    NotificationService.markAsRead.mockResolvedValue({ id: 20, is_read: true, unread_count: 1 });

    render(
      <MemoryRouter>
        <NotificationBell user={{ id: 5, username: "gv01" }} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(NotificationService.getNotifications).toHaveBeenCalledWith(1, 10);
    });

    fireEvent.click(screen.getByRole("button", { name: /Thông báo/i }));

    await waitFor(() => {
      expect(screen.getByText("Đề cương mới nhất")).toBeInTheDocument();
    });

    const scrollList = screen.getByTestId("notification-scroll-list");
    Object.defineProperty(scrollList, "scrollHeight", { value: 500, configurable: true });
    Object.defineProperty(scrollList, "clientHeight", { value: 300, configurable: true });
    Object.defineProperty(scrollList, "scrollTop", { value: 180, configurable: true });

    fireEvent.scroll(scrollList);
    expect(NotificationService.getNotifications).toHaveBeenCalledTimes(2);

    await act(async () => {
      jest.advanceTimersByTime(300);
    });

    await waitFor(() => {
      expect(NotificationService.getNotifications).toHaveBeenCalledWith(2, 10);
      expect(screen.getByText("Đề cương trang 2")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Đề cương mới nhất"));
    await waitFor(() => {
      expect(NotificationService.markAsRead).toHaveBeenCalledWith(20);
      expect(mockNavigate).toHaveBeenCalledWith("/syllabuses/20");
    });
  }, 15000);

  test("truncates long unapprove reason with ellipsis and opens popup with full reason on click", async () => {
    const longReason =
      "Cần bổ sung thêm chuẩn đầu ra CLO3, rà soát lại ma trận CLO-PLO và cập nhật tài liệu tham khảo mới nhất năm 2026.";
    const unapprovePayload = {
      count: 1,
      next: null,
      previous: null,
      unread_count: 1,
      results: [
        {
          id: 31,
          message: `Đề cương "CTDL & GT" bị hủy phê duyệt, lí do: ${longReason}`,
          redirect_url: "/syllabuses/82",
          is_read: false,
          created_at: new Date().toISOString(),
        },
      ],
    };
    NotificationService.getNotifications
      .mockResolvedValueOnce(unapprovePayload)
      .mockResolvedValueOnce(unapprovePayload);
    NotificationService.markAsRead.mockResolvedValue({
      id: 31,
      is_read: true,
      unread_count: 0,
    });

    render(
      <MemoryRouter>
        <NotificationBell user={{ id: 5, username: "gv01" }} />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(NotificationService.getNotifications).toHaveBeenCalledWith(1, 10);
    });

    fireEvent.click(screen.getByRole("button", { name: /Thông báo/i }));

    const truncatedNode = await screen.findByText(
      /Đề cương "CTDL & GT" bị hủy phê duyệt, lí do: .+\.\.\.$/,
    );
    expect(truncatedNode).toBeInTheDocument();

    fireEvent.click(truncatedNode);

    await waitFor(() => {
      expect(NotificationService.markAsRead).toHaveBeenCalledWith(31);
      expect(screen.getByText("Lí do hủy phê duyệt đề cương")).toBeInTheDocument();
      expect(screen.getByText(longReason)).toBeInTheDocument();
    });
    expect(mockNavigate).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Đi tới đề cương" }));
    expect(mockNavigate).toHaveBeenCalledWith("/syllabuses/82");
  }, 15000);
});
