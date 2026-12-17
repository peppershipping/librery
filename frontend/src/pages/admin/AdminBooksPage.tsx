import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { adminApi } from "../../api/admin";
import { getErrorMessage } from "../../api/client";
import BookForm from "../../components/admin/BookForm";
import Pagination from "../../components/Pagination";
import { useDebounced } from "../../hooks/useDebounced";
import { KIND_LABELS, KINDS } from "../../types";
import type { BookDetail, BookKind, BookListItem, BookPage, BookPayload, BookUsage } from "../../types";

const LIMIT = 15;

/** Управление каталогом: поиск, фильтр по виду, изменение и удаление книг. Удаление требует подтверждения. */
export default function AdminBooksPage() {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState<BookKind | "">("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<BookPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [editing, setEditing] = useState<BookDetail | null>(null);
  const [deleting, setDeleting] = useState<{ book: BookListItem; usage: BookUsage } | null>(null);

  const query = useDebounced(q.trim());

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminApi.books({
        q: query || undefined,
        kind: kind || undefined,
        limit: LIMIT,
        offset,
      });
      setPage(data);
      setError(null);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [query, kind, offset]);

  useEffect(() => {
    void load();
  }, [load]);

  const startEdit = async (book: BookListItem) => {
    setNotice(null);
    setDeleting(null);
    try {
      setEditing(await adminApi.book(book.id)); // в списке нет описания — берём полную карточку
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const saveEdit = async (payload: BookPayload) => {
    if (!editing) return;
    const updated = await adminApi.updateBook(editing.id, payload);
    setEditing(null);
    setNotice(`Книга «${updated.title}» сохранена`);
    await load();
  };

  const askDelete = async (book: BookListItem) => {
    setNotice(null);
    setEditing(null);
    try {
      setDeleting({ book, usage: await adminApi.bookUsage(book.id) });
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      await adminApi.deleteBook(deleting.book.id);
      setNotice(`Книга «${deleting.book.title}» удалена`);
      setDeleting(null);
      if (page && page.items.length === 1 && offset > 0) setOffset(offset - LIMIT);
      else await load();
    } catch (err) {
      setError(getErrorMessage(err));
      setDeleting(null);
    }
  };

  return (
    <>
      <div className="panel filters">
        <input
          type="search"
          className="search-input"
          placeholder="Поиск по названию, автору, описанию…"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
          aria-label="Поиск книг"
        />
        <div className="filter-row">
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as BookKind | "");
              setOffset(0);
            }}
            aria-label="Вид литературы"
          >
            <option value="">Вся литература</option>
            {KINDS.map((k) => (
              <option key={k} value={k}>
                {KIND_LABELS[k]}
              </option>
            ))}
          </select>
          <Link className="btn btn-primary btn-sm" to="/admin/books/new">
            + Добавить книгу
          </Link>
        </div>
      </div>

      {notice && <p className="banner banner-info">{notice}</p>}
      {error && <p className="form-error">{error}</p>}

      {editing && (
        <div className="admin-edit">
          <h2>Изменить: {editing.title}</h2>
          <BookForm
            key={editing.id}
            initial={editing}
            submitLabel="Сохранить изменения"
            onSubmit={saveEdit}
            onCancel={() => setEditing(null)}
          />
        </div>
      )}

      {deleting && (
        <div className="confirm-box" role="alertdialog" aria-label="Подтверждение удаления">
          <p>
            Удалить книгу <strong>«{deleting.book.title}»</strong> из каталога?
          </p>
          <p className="muted">
            Вместе с ней будут безвозвратно удалены записи в библиотеках читателей (
            {deleting.usage.library_entries}) и их оценки ({deleting.usage.ratings}).
          </p>
          <div className="form-actions">
            <button className="btn btn-danger" onClick={confirmDelete}>
              Да, удалить
            </button>
            <button className="btn btn-ghost" onClick={() => setDeleting(null)}>
              Отмена
            </button>
          </div>
        </div>
      )}

      {loading && !page && <p className="muted">Загрузка…</p>}
      {page && page.items.length === 0 && !loading && <p className="muted">Книги не найдены.</p>}
      {page && page.items.length > 0 && (
        <div className="table-wrap">
          <table className="ratings-table data-table">
            <thead>
              <tr>
                <th>Название</th>
                <th>Авторы</th>
                <th>Вид</th>
                <th>Год</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody>
              {page.items.map((b) => (
                <tr key={b.id}>
                  <td>
                    <Link to={`/books/${b.id}`}>{b.title}</Link>
                  </td>
                  <td>{b.authors.join(", ") || "—"}</td>
                  <td>{KIND_LABELS[b.kind]}</td>
                  <td>{b.publication_year ?? "—"}</td>
                  <td className="row-actions">
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={() => startEdit(b)}
                      aria-label={`Изменить ${b.title}`}
                    >
                      Изменить
                    </button>
                    <button
                      className="btn btn-ghost btn-sm btn-danger-text"
                      onClick={() => askDelete(b)}
                      aria-label={`Удалить ${b.title}`}
                    >
                      Удалить
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {page && <Pagination total={page.total} limit={LIMIT} offset={offset} onChange={setOffset} />}
    </>
  );
}
