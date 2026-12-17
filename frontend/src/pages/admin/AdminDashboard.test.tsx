import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/admin", () => ({ adminApi: { stats: vi.fn() } }));
vi.mock("../../api/client", () => ({
  api: {},
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : "ошибка"),
}));

import { adminApi } from "../../api/admin";
import AdminDashboard from "./AdminDashboard";

describe("AdminDashboard", () => {
  it("выводит сводку", async () => {
    vi.mocked(adminApi.stats).mockResolvedValue({
      users_total: 12,
      admins_total: 2,
      new_users_7d: 3,
      books_total: 100,
      books_by_kind: { fiction: 60, scientific: 21, applied: 19 },
      library_entries: 45,
      ratings_total: 30,
      avg_rating: 7.8,
      feedback_helpful: 5,
      feedback_not_helpful: 1,
    });
    render(<AdminDashboard />);
    expect(await screen.findByText("100")).toBeInTheDocument();
    expect(screen.getByText(/художественная: 60 · научная: 21 · прикладная: 19/)).toBeInTheDocument();
    expect(screen.getByText("средняя: 7.8")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
  });

  it("показывает ошибку загрузки", async () => {
    vi.mocked(adminApi.stats).mockRejectedValue(new Error("Доступ запрещён"));
    render(<AdminDashboard />);
    expect(await screen.findByText("Доступ запрещён")).toBeInTheDocument();
  });
});
