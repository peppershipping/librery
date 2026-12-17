import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { renderWithStore } from "../test/renderWithStore";
import AdminRoute from "./AdminRoute";

const ui = (
  <Routes>
    <Route path="/" element={<p>Главная</p>} />
    <Route element={<AdminRoute />}>
      <Route path="/admin" element={<p>Админ-панель</p>} />
    </Route>
  </Routes>
);

describe("AdminRoute", () => {
  it("обычного пользователя возвращает на главную", () => {
    renderWithStore(ui, { id: 2, username: "anna", email: "a@example.com", role: "user" });
    expect(screen.queryByText("Админ-панель")).not.toBeInTheDocument();
  });
});
