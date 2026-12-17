import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../api/admin", () => ({
  adminApi: {
    books: vi.fn(),
    book: vi.fn(),
    updateBook: vi.fn(),
    bookUsage: vi.fn(),
    deleteBook: vi.fn(),
    createBook: vi.fn(),
  },
}));
vi.mock("../../api/client", () => ({
  api: {},
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : "ошибка"),
}));

import { adminApi } from "../../api/admin";
import { renderWithStore } from "../../test/renderWithStore";
import type { BookDetail, BookListItem } from "../../types";
import AdminBooksPage from "./AdminBooksPage";

const me = { id: 1, username: "root", email: "root@example.com", role: "admin" as const };
const item = (over: Partial<BookListItem> = {}): BookListItem =>
  ({
    id: 5,
    title: "Краткая история времени",
    description: null,
    publication_year: 1988,
    cover_url: null,
    kind: "scientific",
    authors: ["Стивен Хокинг"],
    genres: ["Физика"],
    ...over,
  }) as BookListItem;
const list = (items: BookListItem[]) => ({
  items,
  total: items.length,
  limit: 15,
  offset: 0,
  interpreted: null,
});

describe("AdminBooksPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(adminApi.books).mockResolvedValue(list([item()]));
  });

  it("выводит каталог с видом литературы", async () => {
    renderWithStore(<AdminBooksPage />, me);
    expect(await screen.findByRole("link", { name: "Краткая история времени" })).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getByText("Научная")).toBeInTheDocument();
    expect(screen.getByText("Стивен Хокинг")).toBeInTheDocument();
  });

  it("удаление: показывает, сколько данных пропадёт, и удаляет только после подтверждения", async () => {
    vi.mocked(adminApi.bookUsage).mockResolvedValue({ library_entries: 4, ratings: 2 });
    vi.mocked(adminApi.deleteBook).mockResolvedValue(undefined);
    renderWithStore(<AdminBooksPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: "Удалить Краткая история времени" }));

    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("(4)");
    expect(dialog).toHaveTextContent("(2)");
    expect(adminApi.deleteBook).not.toHaveBeenCalled();

    vi.mocked(adminApi.books).mockResolvedValue(list([]));
    await userEvent.click(screen.getByRole("button", { name: "Да, удалить" }));
    await waitFor(() => expect(adminApi.deleteBook).toHaveBeenCalledWith(5));
    expect(await screen.findByText(/удалена/)).toBeInTheDocument();
  });

  it("отмена удаления ничего не удаляет", async () => {
    vi.mocked(adminApi.bookUsage).mockResolvedValue({ library_entries: 0, ratings: 0 });
    renderWithStore(<AdminBooksPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: "Удалить Краткая история времени" }));
    await userEvent.click(await screen.findByRole("button", { name: "Отмена" }));
    expect(adminApi.deleteBook).not.toHaveBeenCalled();
  });

  it("изменение: форма заполнена данными книги, сохраняет через API", async () => {
    vi.mocked(adminApi.book).mockResolvedValue({
      ...item(),
      description: "Про космос",
      my_status: null,
    } as unknown as BookDetail);
    vi.mocked(adminApi.updateBook).mockResolvedValue(item({ title: "Новое название" }));
    renderWithStore(<AdminBooksPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: "Изменить Краткая история времени" }));

    const title = await screen.findByLabelText("Название");
    expect(title).toHaveValue("Краткая история времени");
    expect(screen.getByLabelText("Авторы (через запятую)")).toHaveValue("Стивен Хокинг");
    expect(screen.getByLabelText(/Вид литературы \(/)).toHaveValue("scientific");

    await userEvent.clear(title);
    await userEvent.type(title, "Новое название");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить изменения" }));

    await waitFor(() =>
      expect(adminApi.updateBook).toHaveBeenCalledWith(
        5,
        expect.objectContaining({
          title: "Новое название",
          kind: "scientific",
          authors: ["Стивен Хокинг"],
          genres: ["Физика"],
          publication_year: 1988,
          description: "Про космос",
        })
      )
    );
    expect(await screen.findByText(/сохранена/)).toBeInTheDocument();
  });

  it("показывает ошибку сервера при конфликте названия", async () => {
    vi.mocked(adminApi.book).mockResolvedValue({ ...item(), my_status: null } as unknown as BookDetail);
    vi.mocked(adminApi.updateBook).mockRejectedValue(
      new Error("Книга с таким названием и авторами уже есть в каталоге")
    );
    renderWithStore(<AdminBooksPage />, me);
    await userEvent.click(await screen.findByRole("button", { name: "Изменить Краткая история времени" }));
    await userEvent.click(await screen.findByRole("button", { name: "Сохранить изменения" }));
    expect(await screen.findByText(/уже есть в каталоге/)).toBeInTheDocument();
  });
});
