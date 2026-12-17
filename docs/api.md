# REST API «Библиотеки» (v1)

Базовый адрес: `/api/v1` (алиас без версии `/api` тоже работает). Интерактивная
документация: `/docs` (Swagger UI), `/redoc`, схема — `/openapi.json`.
Формат — JSON, кодировка UTF-8. Авторизация — `Authorization: Bearer <access_token>`.

## Единый формат ошибок

```json
{ "detail": "Описание ошибки" }
```

Для 422 дополнительно: `"errors": [{"field": "password", "message": "слишком короткое значение (минимум 8 симв.)"}]`.
Для 500: `"request_id"` для поиска в журнале. Стек вызовов и SQL клиенту не отдаются.

| Код | Когда |
|---|---|
| 400 | некорректный запрос |
| 401 | нет/просрочен токен, неверный логин или пароль |
| 403 | недостаточно прав (не admin) |
| 404 | не найдено **или чужое** (чужие записи библиотеки неотличимы от несуществующих) |
| 409 | конфликт: дубликат, оценка не прочитанной книги |
| 422 | ошибка валидации |
| 429 | превышен лимит запросов (заголовок `Retry-After`) |

## Аутентификация

| Метод | Путь | Доступ | Описание |
|---|---|---|---|
| POST | `/auth/register` | гость | `{username, email, password}` → 201 `{id, username, email, role}`; 409 — имя/email заняты |
| POST | `/auth/login` | гость | `{username, password}` (username или email) → `{access_token, refresh_token, token_type, expires_in}` |
| POST | `/auth/token` | гость | то же в формате OAuth2 password flow (форма) — для кнопки Authorize в Swagger |
| POST | `/auth/refresh` | гость | `{refresh_token}` → новая пара; старый refresh отозван (ротация) |
| POST | `/auth/logout` | гость | `{refresh_token}` → 204; токен отозван. Access-токен не нужен |
| GET | `/auth/me` | user | текущий пользователь |

Валидация: `username` 3–50 (буквы, цифры, `. _ -`), `email` ≤ 254, `password` 8–128.
Роль (`role`) клиентом не задаётся.

## Каталог

| Метод | Путь | Доступ | Описание |
|---|---|---|---|
| GET | `/books` | гость | список; параметры ниже |
| GET | `/books/search` | гость | то же + `smart=true` (умный поиск через LLM) |
| GET | `/books/{id}` | гость | карточка: авторы, жанры, `avg_rating`, `ratings_count`; для вошедшего — `my_status`, `my_rating`, `library_id` |
| POST | `/books` | **admin** | `{title, authors[], genres[], publication_year?, cover_url?, description?}` → 201; 409 — такая книга уже есть |
| GET | `/genres` | гость | список жанров |

Параметры списка: `limit` (1–100, по умолчанию 20), `offset` (≥ 0), `q`, `genre`, `author`,
`year`, `sort` (`relevance` · `title` · `year` · `created`), `order` (`asc` · `desc`).
Ответ: `{items, limit, offset, total}`; у каждой книги для вошедшего пользователя есть
`my_status` и `my_rating`.

## Личная библиотека (user)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/library` | `status`, `sort` (`added` · `title` · `status` · `rating`), `order`, `limit`, `offset` |
| GET | `/library/stats` | `{total, want_to_read, in_progress, read, ratings_count, avg_rating}` |
| POST | `/library` | `{book_id, status?}` → 201; 404 — нет книги; 409 — уже в библиотеке |
| PATCH | `/library/{entry_id}` | `{status}`; чужая запись → 404 |
| DELETE | `/library/{entry_id}` | 204; оценка удаляется, книга каталога остаётся |

Статусы: `want_to_read`, `in_progress`, `read`.

## Оценки

| Метод | Путь | Доступ | Описание |
|---|---|---|---|
| GET | `/books/{id}/rating` | user | моя оценка; 404 — нет |
| POST | `/books/{id}/rating` | user | `{plot, characters, style}` (целые 1–10): 201 — создана, 200 — заменена; 404 — книги нет в библиотеке; 409 — статус не «Прочитано» |
| PATCH | `/books/{id}/rating` | user | частичное изменение критериев (хотя бы один); 404 — оценки ещё нет |
| GET | `/books/{id}/ratings` | гость | все оценки книги (`username`, критерии, итог), с пагинацией |

`total = (plot + characters + style) / 3`, округление до одного знака (например, 9, 9, 8 → 8.7).

## Рекомендации (user)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/recommendations` | `limit`, `offset`. До трёх оценок — `personalized: false`, `message` и популярные книги |
| POST | `/recommendations/feedback` | `{recommendation_id, feedback: "helpful" \| "not_helpful"}` → 201 (впервые) / 200 (обновлено); чужая → 404 |

Элемент: `{id, book, reason, score, signals: {similar_to, genres}, feedback}`.
`reason` — пояснение языковой модели; `null`, если модель недоступна.
Ответ также содержит `personalized`, `ratings_count`, `min_ratings`, `message`, `explanations`.

## Служебные

`GET /health` (также `/api/health`, `/api/v1/health`) — `{"status": "ok"}` или 503, если БД недоступна.
`GET /metrics` — метрики Prometheus (`http_requests_total`, `http_request_duration_seconds`).
Каждый ответ содержит `X-Request-ID`.

## Дополнения версии 4

**Политика пароля (`POST /auth/register`).** 8–128 символов, есть буквы и цифры, не из списка слабых,
не содержит имени пользователя — иначе 422.

**Блокировка подбора пароля (`POST /auth/login`, `/auth/token`).** 5 неудачных попыток за 15 минут для пары
«имя пользователя + IP» (и 20 для имени с любых IP) → 429 с заголовком `Retry-After`; пароль при блокировке не проверяется.

**Кэширование ответов (`GET /books`, `/books/search`, `/books/{id}`, `/genres`).**
Ответ содержит `ETag`, `Cache-Control` и `Vary: Authorization`. Повторный запрос с `If-None-Match: <ETag>`
возвращает `304 Not Modified` без тела. Гостю — `public, max-age=30` (жанры — 300), вошедшему — `private, no-cache`.
Остальные ответы API — `Cache-Control: no-store`. В списках книг поле `description` всегда `null`
(полное описание — в `GET /books/{id}`); ответы больше 1 КБ сжимаются gzip.

## Вид литературы (`kind`)

* `GET /books`, `GET /books/search`, `GET /library` — необязательный параметр `kind=fiction|scientific|applied`; другое значение — 422.
* Книга содержит `kind` (по умолчанию `fiction`); `POST /books` (admin) принимает `kind`.
* `GET /books/{id}` дополнительно возвращает `criteria` — названия `plot`/`characters`/`style` для вида книги и
  `avg_criteria` — средние баллы читателей по каждому критерию (`null`, если оценок нет).
* Тела запросов оценки не менялись: `plot`, `characters`, `style` (1–10), `total` — среднее. Смысл полей задаёт вид книги:
  научная — глубина и достоверность / доступность изложения / новизна; прикладная — практическая польза / структура и подача / актуальность.

## Администрирование (только роль admin; без токена — 401, для user — 403)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/admin/stats` | сводка: пользователи, книги по видам, записи библиотек, оценки, отклики на рекомендации |
| GET | `/admin/users` | `q` (часть имени/email), `role` (`user`/`admin`), `limit`, `offset`; в ответе счётчики `library_count`, `ratings_count` |
| PATCH | `/admin/users/{id}` | `{role: "user"\|"admin"}`; свою роль менять нельзя — 409; нет пользователя — 404 |
| PATCH | `/admin/books/{id}` | частичное изменение (`title`, `description`, `publication_year`, `cover_url`, `kind`, `authors`, `genres`); пустое тело — 422; совпадение названия и авторов с другой книгой — 409 |
| GET | `/admin/books/{id}/usage` | `{library_entries, ratings}` — сколько данных читателей связано с книгой |
| DELETE | `/admin/books/{id}` | 204; каскадно удаляет записи библиотек и оценки; у затронутых читателей сбрасывается кэш рекомендаций |
