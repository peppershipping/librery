import { useState } from "react";
import { Link } from "react-router-dom";
import { adminApi } from "../api/admin";
import BookForm from "../components/admin/BookForm";
import type { Book, BookPayload } from "../types";

/** Добавление книги в общий каталог — доступно только роли admin (ТЗ 13.1 п.9). */
export default function AdminBookPage() {
  const [created, setCreated] = useState<Book | null>(null);
  const [formKey, setFormKey] = useState(0);

  const handleCreate = async (payload: BookPayload) => {
    const book = await adminApi.createBook(payload);
    setCreated(book);
    setFormKey((k) => k + 1); // очистить форму
  };

  return (
    <section>
      <h2>Добавить книгу в каталог</h2>
      {created && (
        <p className="banner banner-info">
          Книга добавлена: <Link to={`/books/${created.id}`}>{created.title}</Link>
        </p>
      )}
      <BookForm key={formKey} submitLabel="Добавить в каталог" onSubmit={handleCreate} />
    </section>
  );
}
