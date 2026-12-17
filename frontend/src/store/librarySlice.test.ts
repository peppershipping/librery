import { configureStore } from "@reduxjs/toolkit";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  api: { get: vi.fn() },
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : "ошибка"),
}));

import { api } from "../api/client";
import reducer, { fetchLibrary } from "./librarySlice";

const query = { sort: "added", order: "desc", limit: 20, offset: 0 } as const;
const makeStore = () => configureStore({ reducer: { library: reducer } });

describe("librarySlice (loading / success / error)", () => {
  beforeEach(() => vi.clearAllMocks());

  it("начальное состояние пустое — это не ошибка (empty)", () => {
    expect(makeStore().getState().library).toEqual({ items: [], total: 0, loading: false, error: null });
  });

  it("success: сохраняет элементы и total, снимает loading", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { items: [{ id: 1 }], total: 1, limit: 20, offset: 0 } });
    const store = makeStore();
    const promise = store.dispatch(fetchLibrary(query));
    expect(store.getState().library.loading).toBe(true);
    await promise;
    const state = store.getState().library;
    expect(state).toMatchObject({ loading: false, total: 1, error: null });
    expect(state.items).toHaveLength(1);
  });

  it("error: сохраняет понятное сообщение", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("Нет связи с сервером"));
    const store = makeStore();
    await store.dispatch(fetchLibrary(query));
    expect(store.getState().library).toMatchObject({ loading: false, error: "Нет связи с сервером" });
  });
});
