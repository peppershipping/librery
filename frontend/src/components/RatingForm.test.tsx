import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  api: { get: vi.fn(), post: vi.fn() },
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : "ошибка"),
}));

import { api } from "../api/client";
import { DEFAULT_CRITERIA } from "../types";
import RatingForm from "./RatingForm";

const get = vi.mocked(api.get);
const post = vi.mocked(api.post);

/** Рендер с ожиданием первичной загрузки оценки (без предупреждений act). */
async function renderForm(ui: React.ReactElement) {
  await act(async () => {
    render(ui);
  });
}

describe("RatingForm", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    get.mockRejectedValue(new Error("404")); // оценки ещё нет
  });

  it("блокирует оценивание, пока статус не «Прочитано» (правило 28)", async () => {
    await renderForm(<RatingForm bookId={1} status="in_progress" />);
    expect(screen.getByText(/Оценка доступна, когда у книги статус «Прочитано»/)).toBeInTheDocument();
    screen.getAllByRole("slider").forEach((s) => expect(s).toBeDisabled());
    expect(screen.queryByRole("button", { name: /оценку/i })).not.toBeInTheDocument();
  });

  it("сразу пересчитывает итоговую оценку как среднее трёх критериев", async () => {
    await renderForm(<RatingForm bookId={1} status="read" />);
    const [plot, characters, style] = screen.getAllByRole("slider");
    fireEvent.change(plot, { target: { value: "9" } });
    fireEvent.change(characters, { target: { value: "9" } });
    fireEvent.change(style, { target: { value: "8" } });
    expect(screen.getByText("8.7")).toBeInTheDocument(); // (9 + 9 + 8) / 3
  });

  it("отправляет три критерия и показывает подтверждение", async () => {
    post.mockResolvedValue({ data: {} });
    const onSaved = vi.fn();
    await renderForm(<RatingForm bookId={5} status="read" onSaved={onSaved} />);
    await userEvent.click(screen.getByRole("button", { name: "Сохранить оценку" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/books/5/rating", { plot: 7, characters: 7, style: 7 })
    );
    expect(await screen.findByText("Оценка сохранена")).toBeInTheDocument();
    expect(onSaved).toHaveBeenCalled();
  });

  it("показывает сообщение сервера при ошибке", async () => {
    post.mockRejectedValue(new Error("Оценивать можно только книги со статусом «Прочитано»"));
    await renderForm(<RatingForm bookId={5} status="read" />);
    await userEvent.click(screen.getByRole("button", { name: "Сохранить оценку" }));
    expect(await screen.findByText(/Оценивать можно только книги/)).toBeInTheDocument();
  });

  it("подставляет ранее выставленную оценку и меняет подпись кнопки", async () => {
    get.mockResolvedValue({ data: { plot: 4, characters: 5, style: 6 } });
    await renderForm(<RatingForm bookId={5} status="read" />);
    expect(await screen.findByRole("button", { name: "Обновить оценку" })).toBeInTheDocument();
    expect(screen.getByText("5.0")).toBeInTheDocument();
  });

  it.each([
    ["fiction", ["Сюжет", "Персонажи", "Язык и стиль"]],
    ["scientific", ["Глубина и достоверность", "Доступность изложения", "Новизна"]],
    ["applied", ["Практическая польза", "Структура и подача", "Актуальность"]],
  ] as const)("показывает критерии вида литературы «%s»", async (kind, labels) => {
    await renderForm(<RatingForm bookId={1} status="read" criteria={DEFAULT_CRITERIA[kind]} />);
    labels.forEach((label) => expect(screen.getByText(label)).toBeInTheDocument());
    expect(screen.getAllByRole("slider")).toHaveLength(3);
  });

  it("для научной книги отправляет те же три поля и считает среднее", async () => {
    post.mockResolvedValue({ data: {} });
    await renderForm(<RatingForm bookId={9} status="read" criteria={DEFAULT_CRITERIA.scientific} />);
    const [a, b, c] = screen.getAllByRole("slider");
    fireEvent.change(a, { target: { value: "10" } });
    fireEvent.change(b, { target: { value: "6" } });
    fireEvent.change(c, { target: { value: "8" } });
    expect(screen.getByText("8.0")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Сохранить оценку" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/books/9/rating", { plot: 10, characters: 6, style: 8 })
    );
  });
});
