import { renderHook, act, waitFor } from "@testing-library/react";
import { message } from "antd";
import { createCrudService } from "../../../services/crud";
import { useCrudManagement } from "../useCrudManagement";
import { authApis } from "../../../config/Apis";

jest.mock("../../../config/Apis", () => ({
  authApis: jest.fn(),
}));

describe("createCrudService & useCrudManagement", () => {
  let mockGet;
  let mockPost;
  let mockPatch;
  let mockDelete;

  beforeEach(() => {
    jest.clearAllMocks();
    mockGet = jest.fn().mockResolvedValue({
      data: { results: [{ id: 1, name: "CNTT" }], count: 1 },
    });
    mockPost = jest.fn().mockResolvedValue({ data: { id: 2, name: "KHMT" } });
    mockPatch = jest.fn().mockResolvedValue({ data: { id: 1, name: "CNTT Mới" } });
    mockDelete = jest.fn().mockResolvedValue({});
    authApis.mockReturnValue({
      get: mockGet,
      post: mockPost,
      patch: mockPatch,
      delete: mockDelete,
    });
    jest.spyOn(message, "success").mockImplementation(() => {});
    jest.spyOn(message, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  test("createCrudService builds query params and calls CRUD endpoints", async () => {
    const svc = createCrudService({
      listEndpoint: "/faculties/",
      detailEndpoint: (id) => `/faculties/${id}/`,
    });

    const res = await svc.list(2, "cntt", { active: true });
    expect(mockGet).toHaveBeenCalledWith("/faculties/?page=2&q=cntt&active=true");
    expect(res).toEqual({ items: [{ id: 1, name: "CNTT" }], total: 1 });

    await svc.create({ name: "KHMT" });
    expect(mockPost).toHaveBeenCalledWith("/faculties/", { name: "KHMT" });

    await svc.update(1, { name: "CNTT Mới" });
    expect(mockPatch).toHaveBeenCalledWith("/faculties/1/", { name: "CNTT Mới" });

    await svc.remove(1);
    expect(mockDelete).toHaveBeenCalledWith("/faculties/1/");
  });

  test("useCrudManagement loads items, validates before save, and preserves page on update", async () => {
    const service = createCrudService({ listEndpoint: "/faculties/" });
    const validateBeforeSave = jest.fn((vals) =>
      vals.name === "DUP" ? "Trùng tên!" : null,
    );

    const { result } = renderHook(() =>
      useCrudManagement({
        service,
        validateBeforeSave,
        debounceMs: 10,
      }),
    );

    await waitFor(() => {
      expect(result.current.items).toHaveLength(1);
    });

    await act(async () => {
      await result.current.handleSave({ name: "DUP" });
    });
    expect(message.error).toHaveBeenCalledWith("Trùng tên!");
    expect(mockPost).not.toHaveBeenCalled();

    await act(async () => {
      await result.current.handleSave({ id: 1, name: "  CNTT Mới  " });
    });
    expect(mockPatch).toHaveBeenCalledWith("/faculties/1/", { id: 1, name: "CNTT Mới" });
    expect(message.success).toHaveBeenCalledWith("Cập nhật thành công!");
  });
});
