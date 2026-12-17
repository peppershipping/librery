-- Проверка планов запросов (ТЗ №17, п. 2.3 и №23, п. 8.1). Выполняйте в тестовой базе с большим объёмом данных
-- (её заполняет backend/scripts/bench_search.py):
--   docker compose exec db psql -U biblioteka -d biblioteka_bench -f /dev/stdin < docs/upgrade/db/explain_checks.sql
-- Что искать в плане: «Seq Scan on books» = чтение всей таблицы (медленно);
--                     «Bitmap Index Scan on idx_books_title_trgm» = индекс работает.

-- 1. Поиск по подстроке в названии (ускоряет idx_books_title_trgm)
EXPLAIN (ANALYZE, BUFFERS)
SELECT b.id FROM books b WHERE b.title ILIKE '%лес%' ORDER BY lower(b.title) LIMIT 20;

-- 2. Поиск по подстроке в имени автора (ускоряет idx_authors_name_trgm)
EXPLAIN (ANALYZE, BUFFERS)
SELECT a.id FROM authors a WHERE a.name ILIKE '%Автор 12%';

-- 3. Полнотекстовый поиск (idx_books_search_vector)
EXPLAIN (ANALYZE, BUFFERS)
SELECT b.id FROM books b WHERE b.search_vector @@ websearch_to_tsquery('russian', 'лес') LIMIT 20;

-- 4. Библиотека пользователя (idx_user_books_user_status_added)
EXPLAIN (ANALYZE, BUFFERS)
SELECT ub.id FROM user_books ub WHERE ub.user_id = 1 AND ub.status = 'read' ORDER BY ub.added_at DESC LIMIT 20;

-- 5. Средняя оценка книги (idx_user_books_book_id + UK ratings.user_book_id)
EXPLAIN (ANALYZE, BUFFERS)
SELECT avg(r.total), count(*) FROM ratings r JOIN user_books ub ON ub.id = r.user_book_id WHERE ub.book_id = 1;
