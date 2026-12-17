# Апгрейд «Библиотеки» по ТЗ (практические занятия №17–23)

Версия 4: доработка v3 под требования ТЗ. Каждое направление ТЗ — отдельный отчёт в форме
«решение и обоснование → артефакты → результаты тестирования».

| ТЗ | Направление | Отчёт | Главные артефакты |
|---|---|---|---|
| №17 | База данных | [01-database.md](01-database.md) | миграции `0001`, `0002`; `db/crud_queries.sql`; `db/explain_checks.sql`; 3НФ и денормализации |
| №18 | Серверная логика | [02-business-rules.md](02-business-rules.md) | 25 бизнес-правил со ссылками на код и тесты |
| №19 | API | [03-api.md](03-api.md) | Swagger/ReDoc/OpenAPI с примерами и кодами ошибок; `api-examples.http` |
| №20 | Аутентификация | [04-auth.md](04-auth.md) | JWT + ротируемый refresh, RBAC, блокировка подбора пароля, политика паролей |
| №21 | Фронтенд ↔ API | [05-frontend-state.md](05-frontend-state.md) | клиент axios с авто-обновлением токена, Redux Toolkit |
| №22 | Безопасность | [06-security.md](06-security.md) | анализ OWASP Top 10, HTTPS, заголовки, контейнер не от root, `scripts/security_scan.sh` |
| №23 | Кэш и оптимизация | [07-performance.md](07-performance.md) | Redis + ETag/304, gzip, индексы `0002`, метрики кэша, `scripts/bench_search.py` |

## Что изменено в коде относительно v3
| Изменение | Файлы |
|---|---|
| Блокировка подбора пароля | `app/lockout.py`, `app/lockout_core.py`, `routers/auth.py` |
| Политика паролей | `schemas.UserCreate` |
| HTTP-кэш (ETag, 304, Cache-Control, Vary), сжатие | `app/http_cache*.py`, `routers/books.py`, `main.py`, `middleware.py` |
| Список каталога без описания | `routers/books._catalog_page` |
| Метрика эффективности кэша | `cache.py` (`cache_operations_total`) |
| Индексы (pg_trgm, составной) | `alembic/versions/0002_…` |
| Описание ошибок и примеры в OpenAPI | `openapi_docs.py`, `schemas.py`, роутеры |
| Контейнер backend не от root | `backend/Dockerfile` |
| Заголовки безопасности (CSP и др.), gzip | `frontend/nginx.conf` |
| HTTPS | `docker-compose.tls.yml`, `frontend/nginx.tls.conf`, `scripts/gen-certs.sh` |
| Тесты: +9 модульных (запущены), +26 интеграционных | `tests/test_unit_lockout.py`, `test_unit_http_cache.py`, `test_api_security.py` |

## Что проверено, а что нет
* **Запущено и пройдено:** 30 модульных проверок (без БД).
* **Проверено статически:** синтаксис и разрешение импортов всего backend, структура nginx-конфигов, скрипт сертификатов (цепочка проверена `openssl verify`).
* **Не запускалось** (в среде разработки нет Docker и PostgreSQL): 92 интеграционные проверки, миграция `0002`, сканеры уязвимостей, замеры производительности. Команды запуска — в README и в самих отчётах; таблицы результатов оставлены пустыми.

## Что нужно от вас
Ответы на «вопросы соответствующей балльной шкалы (уровни 2–5)» из формы отчёта №3/№4 в ТЗ не приложены — пришлите текст вопросов, и я подготовлю ответы по этим отчётам.
