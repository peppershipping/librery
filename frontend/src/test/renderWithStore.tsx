import { configureStore } from "@reduxjs/toolkit";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { Provider } from "react-redux";
import { MemoryRouter } from "react-router-dom";
import authReducer from "../store/authSlice";

/** Рендер страницы с Redux-store (с заданным пользователем) и роутером. */
export function renderWithStore(
  ui: ReactElement,
  user: { id: number; username: string; email: string; role: "user" | "admin" }
) {
  const store = configureStore({
    reducer: { auth: authReducer },
    preloadedState: { auth: { user, status: "ready" as const, error: null } },
  });
  return render(
    <Provider store={store}>
      <MemoryRouter>{ui}</MemoryRouter>
    </Provider>
  );
}
