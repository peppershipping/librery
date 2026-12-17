-- Основные CRUD-запросы «Библиотеки» (то, что выполняет ORM приложения). Значения подставлены для примера.

-- ===== users =====
INSERT INTO users (username, email, password_hash, role)
VALUES ('anna', 'anna@example.com', '$argon2id$...', 'user') RETURNING id;
SELECT id, username, email, role FROM users WHERE lower(username) = 'anna' OR email = 'anna@example.com';

-- ===== refresh_tokens =====
INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (1, '<sha256>', now() + interval '7 days');
UPDATE refresh_tokens SET revoked_at = now() WHERE token_hash = '<sha256>' AND revoked_at IS NULL;   -- logout / ротация

-- ===== books (+ авторы и жанры) =====
INSERT INTO authors (name) VALUES ('Михаил Булгаков') ON CONFLICT (name) DO NOTHING;
INSERT INTO books (title, description, publication_year) VALUES ('Мастер и Маргарита', '...', 1967) RETURNING id;
INSERT INTO book_authors (book_id, author_id) VALUES (1, 1);
SELECT b.id, b.title, b.publication_year FROM books b ORDER BY lower(b.title), b.id LIMIT 20 OFFSET 0;   -- каталог с пагинацией
SELECT count(*) FROM books;                                                                                  -- общее число для пагинации

-- Полнотекстовый поиск + подстрока (как в services/books.py)
SELECT b.id, b.title
FROM books b
WHERE b.search_vector @@ websearch_to_tsquery('russian', 'булгаков')
   OR b.title ILIKE '%булг%'
   OR EXISTS (SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id
              WHERE ba.book_id = b.id AND a.name ILIKE '%булг%')
ORDER BY ts_rank(b.search_vector, websearch_to_tsquery('russian', 'булгаков')) DESC
LIMIT 20;

-- ===== user_books =====
INSERT INTO user_books (user_id, book_id, status) VALUES (1, 1, 'want_to_read');       -- UNIQUE(user_id, book_id) защищает от дубля
UPDATE user_books SET status = 'read' WHERE id = 1 AND user_id = 1;                    -- условие user_id — проверка владельца
DELETE FROM user_books WHERE id = 1 AND user_id = 1;                                   -- оценка удалится каскадом

-- Библиотека: фильтр по статусу, сортировка по дате, страница (покрывается idx_user_books_user_status_added)
SELECT ub.id, ub.book_id, ub.status, ub.added_at
FROM user_books ub WHERE ub.user_id = 1 AND ub.status = 'read'
ORDER BY ub.added_at DESC LIMIT 20 OFFSET 0;

-- ===== ratings =====
-- total пересчитает триггер recalc_rating_total; changed_by для аудита передаётся переменной сеанса
SELECT set_config('app.current_user_id', '1', true);
INSERT INTO ratings (user_book_id, plot, characters, style, total) VALUES (1, 9, 9, 8, 8.7);
UPDATE ratings SET style = 10 WHERE user_book_id = 1;                                  -- попадёт в rating_audit
SELECT plot, characters, style, total FROM ratings WHERE user_book_id = 1;

-- Средняя оценка и число оценок книги
SELECT round(avg(r.total), 1) AS avg_rating, count(*) AS ratings_count
FROM ratings r JOIN user_books ub ON ub.id = r.user_book_id WHERE ub.book_id = 1;

-- ===== recommendations =====
INSERT INTO recommendations (user_id, book_id) VALUES (1, 2) ON CONFLICT (user_id, book_id) DO NOTHING;
UPDATE recommendations SET feedback = 'not_helpful' WHERE id = 1 AND user_id = 1;

-- ===== статистика профиля =====
SELECT status, count(*) FROM user_books WHERE user_id = 1 GROUP BY status;
