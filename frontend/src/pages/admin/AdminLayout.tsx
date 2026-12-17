import { NavLink, Outlet } from "react-router-dom";

const TABS = [
  { to: "/admin", label: "Сводка", end: true },
  { to: "/admin/books", label: "Книги", end: false },
  { to: "/admin/books/new", label: "Добавить книгу", end: true },
  { to: "/admin/users", label: "Пользователи", end: false },
];

/** Каркас админ-панели: заголовок и вкладки. Доступ — только роль admin (AdminRoute + проверка на сервере). */
export default function AdminLayout() {
  return (
    <section>
      <h1>Админ-панель</h1>
      <nav className="admin-tabs" aria-label="Разделы админ-панели">
        {TABS.map((t) => (
          <NavLink key={t.to} to={t.to} end={t.end}>
            {t.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </section>
  );
}
