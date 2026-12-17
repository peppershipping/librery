# Архитектура и паттерны проектирования (ТЗ 23, ПЗ №24)

Приложение — монолит с разделением на слои. Каждый паттерн ниже **присутствует в коде**; ссылки указывают на файлы.

```
backend/app/
  routers/        HTTP: разбор запроса, схема ответа, коды статусов (тонкий слой)
  services/       бизнес-правила и сценарии (Service Layer)
  repositories/   доступ к данным через SQLAlchemy (Repository)
  integrations/   внешние сервисы: языковая модель (Factory)
  models.py       ORM-модели            schemas.py   Pydantic DTO (отдельно от ORM)
  deps.py         внедрение зависимостей (FastAPI Depends)
```

| Паттерн | Где реализован | Что даёт |
|---|---|---|
| **Repository** | `repositories/library.py` (`LibraryRepository`), `repositories/ratings.py` (`RatingRepository`) | Все запросы к `user_books` и `ratings` собраны в одном месте; сервисы не знают про SQL. (SRP, DIP) |
| **Service Layer** | `services/library.py` (`LibraryService`), `services/ratings.py` (`RatingService`), `services/recommender.py`, `services/books.py` | Правила 26–32, 38 живут в сервисах; роутеры стали короче (`routers/library.py` и `ratings.py` — только HTTP). (SRP) |
| **Strategy** | `services/recommender_engine.py`: протокол `RankingStrategy`, реализация `TfidfCosineStrategy`, `DEFAULT_STRATEGY`; `services/recommender._personalized_ranking(strategy=...)` | Алгоритм ранжирования заменяем (например, собственной обученной моделью) без правки вызывающего кода. (OCP, DIP) |
| **Factory** | `integrations/llm_client.py`: `create_llm_client()` → `OpenAICompatibleClient` или `DisabledLLMClient` | Клиент LLM выбирается по настройкам; в тестах подставляется любая реализация с методом `complete()`. |
| **Dependency Injection** | `deps.py`: `get_library_service`, `get_rating_service`, `get_*_repository` | Зависимости передаются через `Depends`; их можно подменять через `app.dependency_overrides`. |
| **Observer / Redux flow** | `frontend/src/store/*` | Компоненты подписаны на состояние store (`useAppSelector`). |
| MVC-подобное разделение | routers → services → repositories → models; React pages → components | Не строгий MVC. |

Доменные ошибки (`services/domain.py`: `NotInLibrary`, `RatingNotAllowed`, `DuplicateEntry`, …) не знают про HTTP;
`errors.py` превращает их в ответ единого формата `{"detail": "..."}`.

## До и после (пример: сохранение оценки)

Раньше обработчик `POST /books/{id}/rating` сам искал запись в БД, проверял статус, считал `total`, создавал строку и
обрабатывал `IntegrityError` (≈40 строк в роутере). Теперь:

```python
# routers/ratings.py — только HTTP-контракт
rating, created = service.upsert(user.id, book_id, payload.plot, payload.characters, payload.style)
if not created:
    response.status_code = 200
return _out(rating, book_id)
```
Правила — в `RatingService.upsert`, запросы — в `RatingRepository`.

## Что проверено (ТЗ 23.4)

| Критерий | Результат |
|---|---|
| Внешнее поведение API не изменилось | все 122 исходных теста (регрессионный набор) проходят после рефакторинга |
| Бизнес-логика вне HTTP-роутера | `RatingService`/`LibraryService` тестируются без HTTP и БД: `tests/test_unit_services.py` (10 тестов, фейковые репозитории) |
| Подмена внешнего AI-клиента | `llm.explain(..., client=Fake())` — `tests/test_unit_services.py` |
| Роутеры library/ratings | было 141 и 157 строк с SQL → стало 66 и 85 строк без SQL (замерено `wc -l`) |

## Что не охвачено рефакторингом

`routers/auth.py`, `routers/books.py` и `services/recommender.py` по-прежнему обращаются к `Session` напрямую. Их можно
привести к тому же виду (`AuthService`, `BookRepository`) тем же способом; в этой версии это сознательно не делалось,
чтобы не расширять изменения без необходимости.

## Стиль кода

* Python: Ruff (`backend/pyproject.toml`, `ruff check .`) — проходит без замечаний.
* TypeScript: ESLint (`frontend/eslint.config.js`), Prettier (`.prettierrc.json`), `tsc --noEmit` — `npm run lint`, `npm run format:check`, `npm run typecheck`.
