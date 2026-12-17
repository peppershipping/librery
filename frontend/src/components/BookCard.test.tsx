import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { Book } from "../types";
import BookCard from "./BookCard";

const book: Book = {
  id: 7,
  title: "Мастер и Маргарита",
  description: null,
  publication_year: 1967,
  cover_url: null,
  kind: "fiction",
  authors: ["Михаил Булгаков"],
  genres: ["Роман", "Фантастика"],
};

const renderCard = (props: Partial<Parameters<typeof BookCard>[0]> = {}) =>
  render(
    <MemoryRouter>
      <BookCard book={book} {...props} />
    </MemoryRouter>
  );

describe("BookCard", () => {
  it("показывает название-ссылку, автора и жанры", () => {
    renderCard();
    expect(screen.getByRole("link", { name: "Мастер и Маргарита" })).toHaveAttribute("href", "/books/7");
    expect(screen.getByText("Михаил Булгаков")).toBeInTheDocument();
    expect(screen.getByText("Роман")).toBeInTheDocument();
  });

  it("показывает статус чтения и оценку пользователя", () => {
    renderCard({ status: "read", rating: 8.7 });
    expect(screen.getByText("Прочитано")).toBeInTheDocument();
    expect(screen.getByText("★ 8.7")).toBeInTheDocument();
  });

  it("помечает научную и прикладную литературу, художественную — нет", () => {
    renderCard({ book: { ...book, kind: "scientific" } });
    expect(screen.getByText("Научная")).toBeInTheDocument();
    cleanup();
    renderCard({ book: { ...book, kind: "applied" } });
    expect(screen.getByText("Прикладная")).toBeInTheDocument();
    cleanup();
    renderCard();
    expect(screen.queryByText("Художественная")).not.toBeInTheDocument();
  });

  it("не показывает блок статуса, если книги нет в библиотеке", () => {
    renderCard();
    expect(screen.queryByText("Прочитано")).not.toBeInTheDocument();
  });
});
