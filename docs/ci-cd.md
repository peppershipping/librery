# CI/CD (ТЗ 26, ПЗ №27)

Файл: `.github/workflows/ci-cd.yml` (GitHub Actions). **Статус: написан, но ни разу не запускался в репозитории** —
считать CI/CD настроенным можно только после первого успешного запуска (ТЗ 26.5).

## Этапы CI (на каждый push и pull request в `main`)

| Job | Шаги | Условие успеха |
|---|---|---|
| `backend` | checkout → pip install → **Ruff** → **pytest + покрытие** (PostgreSQL 16 как service-контейнер) → отчёт `coverage.xml` как артефакт | нет замечаний Ruff; тесты зелёные; покрытие `app/` ≥ 80 % (`--cov-fail-under=80`) |
| `frontend` | checkout → `npm ci` → **ESLint** → **tsc** → **Prettier --check** → **Vitest + покрытие** → **vite build** → артефакт `dist` + `coverage` | все шаги без ошибок |

## CD

| Шаг | Реализация |
|---|---|
| Запуск только из `main` и только после `backend` + `frontend` | `deploy: needs: [backend, frontend]`, `if: push && ref == main` |
| Подтверждение релиза | `environment: production` → включите *Required reviewers* в Settings → Environments |
| Секреты | `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` — GitHub Secrets (в Git их нет) |
| Деплой | SSH на сервер → `deploy/deploy.sh` с `DEPLOY_REF=<sha>` |
| Порядок на сервере | backup БД → сборка образов → запуск (миграции Alembic применяются при старте backend) → healthcheck → **автоматический откат** кода при неудаче |
| Ручной откат | `bash deploy/deploy.sh --rollback` |
| Staging | не предусмотрен (один VPS); при появлении — добавить job `staging` перед `deploy` |

Откат возвращает **код**, а не схему БД: для разрушительных миграций нужен отдельный план
(`alembic downgrade` или `deploy/restore.sh`), перед каждым релизом автоматически делается копия.

## Безопасность pipeline

* `permissions: contents: read` — минимальные права `GITHUB_TOKEN`; деплой не запускается из pull request.
* Сторонние Actions закреплены по мажорной версии; для production рекомендуется закрепить по SHA коммита [УТОЧНИТЬ].
* `.env`, ключи и пароли в репозиторий не попадают (`.gitignore`), в артефактах секретов нет.
* Одновременные запуски для одной ветки сериализуются (`concurrency`).

## Чек-лист первого запуска

1. Создать репозиторий, запушить проект, убедиться, что jobs `backend` и `frontend` зелёные.
2. Добавить секреты и окружение `production` с ревьюерами.
3. На сервере: `/opt/library-app` — клонированный репозиторий с `.env` (см. [deploy.md](deploy.md)).
4. Запушить в `main` → дождаться approval → проверить `https://<домен>/health`.

| Контроль | Правило | Фактическое значение |
|---|---|---|
| CI success rate | обязательные jobs зелёные перед merge | [УТОЧНИТЬ после запуска] |
| Deploy healthcheck | `/health` отвечает 200 | [УТОЧНИТЬ] |
| Проверенный откат | `deploy.sh --rollback` выполнен на стенде | [УТОЧНИТЬ] |
