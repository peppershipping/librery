# №17. База данных

## 1. Данные приложения
11 таблиц (миграции Alembic `0001`, `0002`):

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `users` | учётные записи | `username` UK, `email` UK, `password_hash` (Argon2id), `role` (`user`/`admin`) |
| `books` | каталог | `title`, `description`, `publication_year`, `cover_url`, `search_vector` (tsvector) |
| `authors`, `genres` | справочники | `name` UK |
| `book_authors`, `book_genres` | связи M:N | составной PK `(book_id, author_id)` / `(book_id, genre_id)` |
| `user_books` | книга в личной библиотеке | `status` (ENUM `reading_status`), UK `(user_id, book_id)` |
| `ratings` | оценка прочитанной книги | `plot`, `characters`, `style` 1–10, `total` NUMERIC(3,1), UK `user_book_id` |
| `recommendations` | показанные рекомендации | `reason` (текст ИИ), `feedback` (`helpful`/`not_helpful`), UK `(user_id, book_id)` |
| `refresh_tokens` | refresh-токены | только `token_hash` (SHA-256), `expires_at`, `revoked_at` |
| `rating_audit` | журнал изменений оценок | старые/новые значения, `changed_by`, `changed_at` |

Требования к хранению и доступу: пароли и refresh-токены — только в виде хеша; e-mail — персональные данные (виден только владельцу и не выдаётся в публичных ответах); каталог читается гостями, поэтому для него есть индексы под поиск и кэш.

## 2. Нормализация (до 3НФ)
* **1НФ.** Все поля атомарны: авторы и жанры не хранятся списком в `books`, а вынесены в справочники со связями M:N.
* **2НФ.** Таблицы с составным ключом (`book_authors`, `book_genres`) не содержат неключевых атрибутов; во всех остальных таблицах ключ простой (`id`), частичных зависимостей быть не может.
* **3НФ.** Нет транзитивных зависимостей: имя автора и жанра хранится один раз; статус чтения (`user_books`) и оценка (`ratings`) зависят от пары «пользователь — книга», а не от книги или пользователя по отдельности.

### Осознанные денормализации
| Что | Почему допустимо | Чем гарантируется согласованность |
|---|---|---|
| `ratings.total` — производная от трёх критериев | нужна для сортировки и средних без пересчёта на лету | триггер БД `recalc_rating_total` + приложение считает по той же формуле + CHECK 1–10 |
| `books.search_vector` — производная от названия, авторов, жанров, описания | полнотекстовый поиск с GIN-индексом | пересчёт `refresh_search_vector` при создании книги (`services/books.py`) |
| `recommendations.reason` — сохранённый текст ИИ | повторный вызов LLM стоит денег и времени | запись создаётся один раз на пару «пользователь — книга» |
| `rating_audit` без внешних ключей | журнал должен пережить удаление оценки и книги | вставляется триггером `audit_rating_change` |

## 3. Целостность данных
* **Ключи и уникальность:** PK у всех таблиц; UK на `username`, `email`, `(user_id, book_id)`, `user_book_id`, `token_hash`.
* **CHECK:** `role IN ('user','admin')`, критерии оценки `BETWEEN 1 AND 10`, `total BETWEEN 1 AND 10`, `publication_year > 0`, `feedback IN ('helpful','not_helpful')`.
* **ENUM:** `reading_status ('want_to_read','in_progress','read')`.
* **Каскады:** удаление пользователя → удаляются его `user_books`, `recommendations`, `refresh_tokens`; удаление книги → связи, записи библиотеки и рекомендации; удаление записи библиотеки → её оценка. Автор и жанр, на которые ссылаются книги, удалить нельзя (`ON DELETE RESTRICT`).

## 4. Индексы
| Индекс | Зачем |
|---|---|
| `idx_books_search_vector` (GIN) | полнотекстовый поиск `search_vector @@ query` |
| `idx_books_title_lower`, `idx_books_year` | сортировка и фильтр по названию и году |
| `idx_user_books_user_id/status/book_id` | выборки библиотеки и оценок книги |
| `idx_book_authors_author_id`, `idx_book_genres_genre_id` | фильтр каталога по автору и жанру |
| **`idx_books_title_trgm`, `idx_authors_name_trgm` (GIN, pg_trgm)** — миграция `0002` | поиск по подстроке `ILIKE '%текст%'`, который B-tree не ускоряет |
| **`idx_user_books_user_status_added` (user_id, status, added_at DESC)** — миграция `0002` | список библиотеки: фильтр, сортировка и страница одним индексом |

## 5. Реализация
* **Схема и миграции:** `backend/alembic/versions/0001_initial.py` (DDL, триггеры), `0002_search_and_library_indexes.py` (индексы). Применяются при старте backend (`start.sh`) или `alembic upgrade head`; откат — `alembic downgrade base`.
* **Начальные данные:** `backend/app/seed_data.py` (23 книги), загрузка — `services/bootstrap.py` при `SEED_DEMO_DATA=true`.
* **CRUD-запросы:** `docs/upgrade/db/crud_queries.sql` (чистый SQL) и ORM-реализация в `app/routers/*`, `app/services/*`.
* **Проверка планов:** `docs/upgrade/db/explain_checks.sql`; замер — `backend/scripts/bench_search.py` (см. `07-performance.md`).

## 6. Результаты тестирования
| Проверка | Как | Статус |
|---|---|---|
| Миграции применяются и откатываются | фикстура `migrated_db` (`downgrade base` → `upgrade head`) | написана, **не запускалась** (нужен PostgreSQL) |
| Триггер пересчитывает `total`, аудит пишет `changed_by` | `test_api_library_ratings.py` | написаны, **не запускались** |
| Каскады (удаление записи библиотеки удаляет оценку) | `test_deleting_library_entry_removes_rating_but_keeps_book` | написан, **не запускался** |
| Производительность запросов «до/после» | `scripts/bench_search.py` | **результаты не получены** — запустите и заполните таблицу в `07-performance.md` |
