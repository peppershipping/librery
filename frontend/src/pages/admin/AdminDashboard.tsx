import { useEffect, useState } from "react";
import { adminApi } from "../../api/admin";
import { getErrorMessage } from "../../api/client";
import { KIND_LABELS, KINDS } from "../../types";
import type { AdminStats } from "../../types";

function Card({ title, value, hint }: { title: string; value: string | number; hint?: string }) {
  return (
    <div className="stat-card">
      <span className="stat-title">{title}</span>
      <strong className="stat-value">{value}</strong>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  );
}

/** Сводка: сколько пользователей, книг, записей в библиотеках, оценок и откликов на рекомендации. */
export default function AdminDashboard() {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi
      .stats()
      .then(setStats)
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  if (error) return <p className="form-error">{error}</p>;
  if (!stats) return <p className="muted">Загрузка…</p>;

  return (
    <>
      <div className="stat-grid">
        <Card
          title="Пользователи"
          value={stats.users_total}
          hint={`админов: ${stats.admins_total} · новых за 7 дней: ${stats.new_users_7d}`}
        />
        <Card
          title="Книги в каталоге"
          value={stats.books_total}
          hint={KINDS.map((k) => `${KIND_LABELS[k].toLowerCase()}: ${stats.books_by_kind[k]}`).join(" · ")}
        />
        <Card title="Записей в библиотеках" value={stats.library_entries} />
        <Card
          title="Оценок"
          value={stats.ratings_total}
          hint={stats.avg_rating != null ? `средняя: ${stats.avg_rating.toFixed(1)}` : "пока нет"}
        />
        <Card
          title="Отклики на рекомендации"
          value={stats.feedback_helpful + stats.feedback_not_helpful}
          hint={`полезно: ${stats.feedback_helpful} · не полезно: ${stats.feedback_not_helpful}`}
        />
      </div>
    </>
  );
}
