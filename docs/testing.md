# Тестирование (ТЗ 15.5, 24; ПЗ №25)

## Уровни

| Уровень | Инструмент | Где | Что проверяет |
|---|---|---|---|
| Модульные (backend) | pytest | `backend/tests/test_unit_*.py` | расчёт `total`, сервисы с фейковыми репозиториями, фабрика LLM, стратегия ранжирования, lockout, rate limit, кэш |
| Интеграционные (backend) | pytest + TestClient на реальном PostgreSQL | `backend/tests/test_api_*.py`, `test_db_roles.py` | маршруты, коды ошибок, владение записями, триггеры БД, аудит, права роли `app_user` |
| Модульные (frontend) | Vitest + React Testing Library | `frontend/src/**/*.test.ts(x)` | `RatingForm` (блокировка до «Прочитано», пересчёт итога, ошибки), `BookCard`, обработка ошибок и таймаута API, `librarySlice` (loading/success/error), хранение токенов |
| Статический анализ | Ruff, ESLint, `tsc --noEmit`, Prettier | CI | стиль, типы, потенциальные дефекты |
| Нагрузочные | k6 | `load/k6-load.js` | 100 RPS × 10 мин, p95 ≤ 500 мс, ошибки < 1 % |
| Безопасность | `scripts/security_scan.sh` (pip-audit, bandit, npm audit, OWASP ZAP) | вручную | зависимости, код, динамическое сканирование |

## Запуск

```bash
# backend (нужен PostgreSQL; команды для Docker — в README)
cd backend && pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql+psycopg://biblioteka:biblioteka@localhost:5432/biblioteka_test pytest --cov=app
ruff check .

# frontend
cd frontend && npm ci
npm run lint && npm run typecheck && npm run format:check
npm test              # Vitest
npm run test:coverage
```

## Фактические результаты (запущено при подготовке этой версии)

| Проверка | Результат |
|---|---|
| backend pytest | **168 passed** (122 исходных + 10 сервисных + 8 по ролям БД + 15 по видам литературы и каталогу + 13 по админ-панели) |
| backend покрытие `app/` | **90 %** (цель ТЗ для критичной логики ≥ 80 % выполнена; `services/ratings.py` 98 %, `services/library.py` 97 %, `routers/*` для library/ratings/recommendations 100 %) |
| `ruff check .` | без замечаний |
| frontend Vitest | **37 passed** (9 файлов, включая страницы админ-панели) |
| `npm run lint`, `typecheck`, `format:check`, `build` | без ошибок |

Покрытие frontend по всему проекту невелико: тестами охвачены `RatingForm`, `BookCard`, API-клиент, токены и
`librarySlice`; страницы (`pages/*`), `authSlice` и `recommendationsSlice` тестами не покрыты. Общий процент не заявляется.

## Нагрузочное тестирование — результаты не получены

k6-сценарий готов, но **замеры не проводились**: в среде подготовки нет Docker и стенда. Значения ниже — целевые, а не факт.

| Дата/версия | Инструмент | Профиль | RPS | p50 | p95 | Ошибки | CPU/RAM | Вывод |
|---|---|---|---|---|---|---|---|---|
| [УТОЧНИТЬ] | k6 | Каталог 10 мин | 100 | [измерить] | [измерить] | [измерить] | [измерить] | [УТОЧНИТЬ] |
| [УТОЧНИТЬ] | k6 | Смешанный API 10 мин | 100 | [измерить] | [измерить] | [измерить] | [измерить] | [УТОЧНИТЬ] |

Перед тестом отключите rate limiting (`RATE_LIMIT_ENABLED=false`).

## Дефекты, найденные при подготовке версии

| ID | Описание | Приоритет | Причина | Исправление | Регрессионный тест | Статус |
|---|---|---|---|---|---|---|
| BUG-001 | Миграция роли `app_user`: пароль со знаком `%` сохранялся искажённо, вход под ролью не проходил | P2 | драйвер psycopg принимает `%` в готовом SQL за плейсхолдер | `%` экранируется в `alembic/versions/0003_app_db_role.py` (`_run`) | `tests/test_db_roles.py` (пароль `p%ss'w0rd`) | закрыт |

## Автоматизация

Все проверки запускает CI (`.github/workflows/ci-cd.yml`, см. [ci-cd.md](ci-cd.md)): отчёты покрытия сохраняются как артефакты сборки.
