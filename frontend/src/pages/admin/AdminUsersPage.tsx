import { useCallback, useEffect, useState } from "react";
import { adminApi } from "../../api/admin";
import { getErrorMessage } from "../../api/client";
import Pagination from "../../components/Pagination";
import { useDebounced } from "../../hooks/useDebounced";
import { useAppSelector } from "../../store";
import type { AdminUser, Page } from "../../types";

const LIMIT = 15;
type Role = "user" | "admin";
const ROLE_LABELS: Record<Role, string> = { user: "Пользователь", admin: "Администратор" };

/** Пользователи и роли. Роль меняется после подтверждения и действует сразу; свою роль менять нельзя. */
export default function AdminUsersPage() {
  const me = useAppSelector((s) => s.auth.user);
  const [q, setQ] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Page<AdminUser> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState<{ user: AdminUser; role: Role } | null>(null);

  const query = useDebounced(q.trim());

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setPage(await adminApi.users({ q: query || undefined, role: role || undefined, limit: LIMIT, offset }));
      setError(null);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [query, role, offset]);

  useEffect(() => {
    void load();
  }, [load]);

  const confirmChange = async () => {
    if (!pending) return;
    try {
      const updated = await adminApi.setRole(pending.user.id, pending.role);
      setPage((p) => (p ? { ...p, items: p.items.map((u) => (u.id === updated.id ? updated : u)) } : p));
      setNotice(`Роль пользователя ${updated.username}: ${ROLE_LABELS[updated.role].toLowerCase()}`);
      setError(null);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setPending(null);
    }
  };

  return (
    <>
      <div className="panel filters">
        <input
          type="search"
          className="search-input"
          placeholder="Поиск по имени или email…"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
          aria-label="Поиск пользователей"
        />
        <div className="filter-row">
          <select
            value={role}
            onChange={(e) => {
              setRole(e.target.value as Role | "");
              setOffset(0);
            }}
            aria-label="Роль"
          >
            <option value="">Все роли</option>
            <option value="user">Пользователи</option>
            <option value="admin">Администраторы</option>
          </select>
        </div>
      </div>

      {notice && <p className="banner banner-info">{notice}</p>}
      {error && <p className="form-error">{error}</p>}

      {pending && (
        <div className="confirm-box" role="alertdialog" aria-label="Подтверждение смены роли">
          <p>
            Изменить роль пользователя <strong>{pending.user.username}</strong> на «
            {ROLE_LABELS[pending.role]}»?
          </p>
          <p className="muted">Изменение вступит в силу сразу, при следующем запросе пользователя.</p>
          <div className="form-actions">
            <button className="btn btn-primary" onClick={confirmChange}>
              Подтвердить
            </button>
            <button className="btn btn-ghost" onClick={() => setPending(null)}>
              Отмена
            </button>
          </div>
        </div>
      )}

      {loading && !page && <p className="muted">Загрузка…</p>}
      {page && page.items.length === 0 && !loading && <p className="muted">Пользователи не найдены.</p>}
      {page && page.items.length > 0 && (
        <div className="table-wrap">
          <table className="ratings-table data-table">
            <thead>
              <tr>
                <th>Пользователь</th>
                <th>Email</th>
                <th>Роль</th>
                <th>Регистрация</th>
                <th>Книг</th>
                <th>Оценок</th>
                <th>Действие</th>
              </tr>
            </thead>
            <tbody>
              {page.items.map((u) => {
                const isMe = me?.id === u.id;
                const target: Role = u.role === "admin" ? "user" : "admin";
                return (
                  <tr key={u.id}>
                    <td>
                      {u.username} {isMe && <span className="muted">(это вы)</span>}
                    </td>
                    <td>{u.email}</td>
                    <td>
                      <span className={`badge ${u.role === "admin" ? "badge-rating" : ""}`}>
                        {ROLE_LABELS[u.role]}
                      </span>
                    </td>
                    <td>{new Date(u.created_at).toLocaleDateString("ru-RU")}</td>
                    <td>{u.library_count}</td>
                    <td>{u.ratings_count}</td>
                    <td>
                      <button
                        className="btn btn-outline btn-sm"
                        disabled={isMe}
                        title={isMe ? "Свою роль изменить нельзя" : undefined}
                        onClick={() => setPending({ user: u, role: target })}
                        aria-label={`${target === "admin" ? "Сделать администратором" : "Сделать пользователем"}: ${u.username}`}
                      >
                        {target === "admin" ? "Сделать админом" : "Сделать пользователем"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {page && <Pagination total={page.total} limit={LIMIT} offset={offset} onChange={setOffset} />}
    </>
  );
}
