import { api } from "./client";
import type {
  AdminStats,
  AdminUser,
  Book,
  BookDetail,
  BookKind,
  BookPage,
  BookPayload,
  BookUsage,
  Page,
} from "../types";

/** Запросы панели администратора (все маршруты требуют роль admin; права проверяет сервер). */
export const adminApi = {
  stats: () => api.get<AdminStats>("/admin/stats").then((r) => r.data),

  users: (params: { q?: string; role?: "user" | "admin"; limit: number; offset: number }) =>
    api.get<Page<AdminUser>>("/admin/users", { params }).then((r) => r.data),
  setRole: (id: number, role: "user" | "admin") =>
    api.patch<AdminUser>(`/admin/users/${id}`, { role }).then((r) => r.data),

  books: (params: { q?: string; kind?: BookKind; limit: number; offset: number }) =>
    api.get<BookPage>("/books/search", { params }).then((r) => r.data),
  book: (id: number) => api.get<BookDetail>(`/books/${id}`).then((r) => r.data),
  createBook: (payload: BookPayload) => api.post<Book>("/books", payload).then((r) => r.data),
  updateBook: (id: number, payload: BookPayload) =>
    api.patch<Book>(`/admin/books/${id}`, payload).then((r) => r.data),
  bookUsage: (id: number) => api.get<BookUsage>(`/admin/books/${id}/usage`).then((r) => r.data),
  deleteBook: (id: number) => api.delete(`/admin/books/${id}`).then(() => undefined),
};
