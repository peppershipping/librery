import { useState } from "react";
import type { FormEvent } from "react";
import { getErrorMessage } from "../../api/client";
import { KIND_LABELS, KINDS } from "../../types";
import type { Book, BookKind, BookPayload } from "../../types";

interface Props {
  /** Книга для редактирования; без неё форма создаёт новую. */
  initial?: Pick<
    Book,
    "title" | "kind" | "authors" | "genres" | "publication_year" | "cover_url" | "description"
  >;
  submitLabel: string;
  onSubmit: (payload: BookPayload) => Promise<void>;
  onCancel?: () => void;
}

const splitList = (value: string) =>
  value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

/** Форма книги для админ-панели: используется и для добавления, и для изменения. Ошибки сервера показываются под формой. */
export default function BookForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [kind, setKind] = useState<BookKind>(initial?.kind ?? "fiction");
  const [authors, setAuthors] = useState(initial?.authors.join(", ") ?? "");
  const [genres, setGenres] = useState(initial?.genres.join(", ") ?? "");
  const [year, setYear] = useState(initial?.publication_year ? String(initial.publication_year) : "");
  const [cover, setCover] = useState(initial?.cover_url ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await onSubmit({
        title,
        kind,
        authors: splitList(authors),
        genres: splitList(genres),
        publication_year: year ? Number(year) : null,
        cover_url: cover.trim() || null,
        description: description.trim() || null,
      });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="panel manual-form" onSubmit={handleSubmit}>
      <label>
        Название
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} required />
      </label>
      <label>
        Вид литературы (от него зависят критерии оценки)
        <select value={kind} onChange={(e) => setKind(e.target.value as BookKind)}>
          {KINDS.map((k) => (
            <option key={k} value={k}>
              {KIND_LABELS[k]}
            </option>
          ))}
        </select>
      </label>
      <label>
        Авторы (через запятую)
        <input value={authors} onChange={(e) => setAuthors(e.target.value)} />
      </label>
      <label>
        Жанры (через запятую)
        <input value={genres} onChange={(e) => setGenres(e.target.value)} />
      </label>
      <label>
        Год публикации
        <input type="number" min={1} max={2100} value={year} onChange={(e) => setYear(e.target.value)} />
      </label>
      <label>
        Ссылка на обложку (http/https)
        <input type="url" value={cover} onChange={(e) => setCover(e.target.value)} />
      </label>
      <label>
        Описание
        <textarea rows={5} value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>
      {error && <p className="form-error">{error}</p>}
      <div className="form-actions">
        <button className="btn btn-primary" type="submit" disabled={saving}>
          {saving ? "Сохраняю…" : submitLabel}
        </button>
        {onCancel && (
          <button className="btn btn-ghost" type="button" onClick={onCancel}>
            Отмена
          </button>
        )}
      </div>
    </form>
  );
}
