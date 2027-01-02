import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { Modal, message } from "antd";
import TemplateManagement from "../TemplateManagement";
import { authApis, springApi } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
  springApi: jest.fn(),
  endpoints: {
    templates: "/templates/",
    "publish-template": (id) => `/api/publish-template/${id}`,
    "template-notify-published": (id) => `/templates/${id}/notify-published/`,
  },
}));

describe("TemplateManagement", () => {
  let mockGet;
  let mockPost;
  let mockDelete;
  let mockSpringPost;

  const sampleTemplates = [
    { id: 1, name: "Mau Chuan 2025", version: "v1.0", is_active: true, status: "Published" },
    { id: 2, name: "Mau Nhap 2026", version: "v2.0", is_active: false, status: "Draft" },
  ];

  beforeEach(() => {
    jest.clearAllMocks();
    mockGet = jest.fn().mockResolvedValue({
      status: 200,
      data: { results: sampleTemplates, count: 2 },
    });
    mockPost = jest.fn().mockResolvedValue({ status: 201, data: {} });
    mockDelete = jest.fn().mockResolvedValue({ status: 204 });
    mockSpringPost = jest.fn().mockResolvedValue({ status: 200, data: "OK" });

    authApis.mockReturnValue({ get: mockGet, post: mockPost, delete: mockDelete });
    springApi.mockReturnValue({ post: mockSpringPost });

    jest.spyOn(message, "success").mockImplementation(() => {});
    jest.spyOn(message, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  it("loads templates and displays Published and Draft status tags", async () => {
    render(
      <MemoryRouter>
        <TemplateManagement />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Mau Chuan 2025")).toBeInTheDocument();
    });
    expect(screen.getByText("Mau Nhap 2026")).toBeInTheDocument();
    expect(screen.getByText("Đã ban hành")).toBeInTheDocument();
    expect(screen.getByText("Bản nháp")).toBeInTheDocument();
  });

  it("calls Spring Boot publish-template endpoint when confirming publish modal", async () => {
    jest.spyOn(Modal, "confirm").mockImplementation(({ onOk }) => {
      onOk();
    });

    render(
      <MemoryRouter>
        <TemplateManagement />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Mau Nhap 2026")).toBeInTheDocument();
    });

    const publishBtn = screen
      .getAllByText("Ban hành")
      .map((el) => el.closest("button"))
      .find((btn) => btn && !btn.disabled);
    fireEvent.click(publishBtn);

    await waitFor(() => {
      expect(mockSpringPost).toHaveBeenCalledWith("/api/publish-template/2");
    });
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/templates/2/notify-published/");
    });
    expect(message.success).toHaveBeenCalledWith("OK");
  });

  it("shows error message when Spring Boot publish request fails", async () => {
    mockSpringPost.mockRejectedValueOnce(new Error("Connection refused"));
    jest.spyOn(Modal, "confirm").mockImplementation(({ onOk }) => {
      onOk();
    });

    render(
      <MemoryRouter>
        <TemplateManagement />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Mau Nhap 2026")).toBeInTheDocument();
    });

    const publishBtn = screen
      .getAllByText("Ban hành")
      .map((el) => el.closest("button"))
      .find((btn) => btn && !btn.disabled);
    fireEvent.click(publishBtn);

    await waitFor(() => {
      expect(message.error).toHaveBeenCalledWith("Connection refused");
    });
  });
});
