import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../api/admin", () => ({ adminApi: { users: vi.fn(), setRole: vi.fn() } }));
vi.mock("../../api/client", () => ({
  api: {},
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : "ошибка"),
}));

import { adminApi } from "../../api/admin";
import { renderWithStore } from "../../test/renderWithStore";
import type { AdminUser } from "../../types";
import AdminUsersPage from "./AdminUsersPage";

const me = { id: 1, username: "root", email: "root@example.com", role: "admin" as const };
const row = (over: Partial<AdminUser>): AdminUser => ({
  id: 2,
  username: "anna",
  email: "anna@example.com",
  role: "user",
  created_at: "2026-12-01T10:00:00Z",
  library_count: 3,
  ratings_count: 2,
  ...over,
});
const page = (items: AdminUser[]) => ({ items, total: items.length, limit: 15, offset: 0 });

describe("AdminUsersPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(adminApi.users).mockResolvedValue(
      page([row({ id: 1, username: "root", email: "root@example.com", role: "admin" }), row({})])
    );
  });

  it("показывает пользователей со счётчиками, свою роль менять нельзя", async () => {
    renderWithStore(<AdminUsersPage />, me);
    expect(await screen.findByText("anna@example.com")).toBeInTheDocument();
    expect(screen.getByText("(это вы)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Сделать пользователем: root/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Сделать администратором: anna/ })).toBeEnabled();
  });

  it("меняет роль только после подтверждения и обновляет строку", async () => {
    vi.mocked(adminApi.setRole).mockResolvedValue(row({ role: "admin" }));
    renderWithStore(<AdminUsersPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: /Сделать администратором: anna/ }));

    expect(adminApi.setRole).not.toHaveBeenCalled(); // сначала запрос подтверждения
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("anna");
    await userEvent.click(screen.getByRole("button", { name: "Подтвердить" }));

    await waitFor(() => expect(adminApi.setRole).toHaveBeenCalledWith(2, "admin"));
    expect(await screen.findByText(/Роль пользователя anna: администратор/)).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Сделать пользователем: anna/ })).toBeInTheDocument();
  });

  it("отмена не меняет роль", async () => {
    renderWithStore(<AdminUsersPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: /Сделать администратором: anna/ }));
    await userEvent.click(screen.getByRole("button", { name: "Отмена" }));
    expect(adminApi.setRole).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("показывает ошибку сервера", async () => {
    vi.mocked(adminApi.setRole).mockRejectedValue(new Error("Нельзя изменить собственную роль"));
    renderWithStore(<AdminUsersPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: /Сделать администратором: anna/ }));
    await userEvent.click(screen.getByRole("button", { name: "Подтвердить" }));
    expect(await screen.findByText("Нельзя изменить собственную роль")).toBeInTheDocument();
  });

  it("пустой результат и ошибка загрузки", async () => {
    vi.mocked(adminApi.users).mockResolvedValueOnce(page([]));
    renderWithStore(<AdminUsersPage />, me);
    expect(await screen.findByText("Пользователи не найдены.")).toBeInTheDocument();
  });

  it("ошибка загрузки списка", async () => {
    vi.mocked(adminApi.users).mockRejectedValue(new Error("Нет связи с сервером"));
    renderWithStore(<AdminUsersPage />, me);
    expect(await screen.findByText("Нет связи с сервером")).toBeInTheDocument();
  });
});
