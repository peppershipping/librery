# Развёртывание и инфраструктура (ТЗ 16, 25; ПЗ №26)

> Статус: скрипты и конфигурации написаны и проверены статически (`bash -n`, `shellcheck`, разбор YAML).
> **На реальном сервере не запускались** — прогон и заполнение таблицы проверок остаются за вами.

## 1. Конфигурация сервера

| Параметр | Значение |
|---|---|
| Тип | VPS, Ubuntu 22.04/24.04 LTS, 2 vCPU, 4 ГБ RAM, SSD от 40 ГБ |
| Провайдер, тариф | [УТОЧНИТЬ] |
| Контейнеры | nginx (статика + reverse proxy + TLS), backend (FastAPI), db (PostgreSQL 16), redis |
| Порты | 22, 80, 443 (наружу); 5432, 6379, 8000 — только внутри docker-сети |

## 2. Подготовка сервера — `deploy/server-setup.sh`

```bash
sudo DEPLOY_PUBKEY="ssh-ed25519 AAAA... you@pc" bash deploy/server-setup.sh
```
Делает: обновления + unattended-upgrades; пользователь `deploy`; Docker Engine + Compose plugin из официального
репозитория; SSH только по ключу, без root; UFW (deny incoming, 22/80/443); fail2ban для SSH.
Перед отключением паролей скрипт требует публичный ключ. **Проверьте вход по ключу в отдельной сессии.**

## 3. Первый запуск

```bash
git clone <URL РЕПОЗИТОРИЯ> /opt/library-app && cd /opt/library-app     # [УТОЧНИТЬ URL]
cp .env.prod.example .env && chmod 600 .env                              # APP_DOMAIN, пароли БД
cp backend/.env.example backend/.env && chmod 600 backend/.env           # JWT_SECRET_KEY, ADMIN_*, OPENAI_API_KEY
LE_EMAIL=you@example.com bash deploy/init-letsencrypt.sh                 # HTTPS
```
В `backend/.env` обязательно смените `JWT_SECRET_KEY` и пароль администратора. В production
(`docker-compose.prod.yml`) включено: `APP_ENV=production` (запрещает дефолтный секрет), `DOCS_ENABLED=false`,
порты БД и backend наружу не публикуются, приложение работает под ролью БД `app_user` (только DML), миграции — под владельцем.
Нужен Docker Compose ≥ 2.24.

## 4. Обновление — `deploy/deploy.sh`

`DEPLOY_REF=<ветка|тег|sha> bash deploy/deploy.sh` → получить версию → **резервная копия БД** → сборка → запуск
(миграции Alembic при старте backend) → healthcheck `https://<домен>/health` → при неудаче автоматический откат кода.
Ручной откат: `bash deploy/deploy.sh --rollback`. Откат не меняет схему БД (см. [ci-cd.md](ci-cd.md)).
Автоматически запускается из CI после approval.

## 5. Безопасность

| Область | Настройка |
|---|---|
| Периметр | UFW; при облачном VPS — ещё и security group |
| SSH | только ключи, `PermitRootLogin no`, fail2ban; по возможности ограничить доверенным IP |
| TLS | Let's Encrypt, продление `deploy/renew-certs.sh` (cron), редирект 80→443, HSTS в `nginx.prod.conf.template` |
| Nginx | `server_tokens off`, CSP, `X-Frame-Options`, `nosniff`, `/metrics`, `/docs` наружу не проксируются |
| Секреты | `.env` с правами 600, вне Git; не попадают в образы и логи |
| БД | роль `app_user` без права менять схему (миграция `0003`, тест `tests/test_db_roles.py`) |

## 6. Мониторинг и логи

`docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d` — Prometheus (метрики backend:
RPS, p95, доля 5xx), node-exporter (CPU/RAM/диск), Grafana. Порты привязаны к `127.0.0.1`
(доступ через SSH-туннель). Правила алертов — `monitoring/alerts.yml` (5xx > 1 % за 5 мин, p95 > 500 мс, backend недоступен).
Внешняя проверка — Uptime Kuma на `/health`. Доставка алертов в Telegram [УТОЧНИТЬ: бот и chat_id].
Логи: `docker compose logs`, настроить logrotate/лимиты драйвера; в логах нет паролей, токенов и ключей, есть `request_id`.
Дашборды Grafana не поставляются — создайте в интерфейсе.

## 7. Резервное копирование и восстановление

| Что | Как |
|---|---|
| Копия | `deploy/backup.sh`: `pg_dump -Fc`, проверка читаемости, хранение 7 дней, опционально gpg-шифрование (`BACKUP_GPG_RECIPIENT`) и выгрузка в S3 (`S3_URI`) |
| Расписание | `deploy/crontab.example` (ежедневно 03:10) |
| Проверка копии | `deploy/restore.sh --test <файл>`: восстановление во временную БД, подсчёт строк, удаление; печатает время восстановления |
| Восстановление | остановить backend → `deploy/restore.sh --apply <файл>` → запустить backend → smoke-тесты |
| WAL / PITR | не настроено; при необходимости добавить архивирование WAL |

Копия на том же VPS не спасёт при потере сервера — настройте внешнее хранилище. Высокая доступность ограничена одним
узлом: healthcheck и `restart: unless-stopped` помогают при сбоях контейнеров, но не заменяют резервный сервер.

## 8. Чек-лист проверки после деплоя

| Проверка | Ожидание | Результат |
|---|---|---|
| `https://<домен>/health` | 200 `{"status":"ok"}` | [ЗАПОЛНИТЬ] |
| HTTP → HTTPS | 301 | [ЗАПОЛНИТЬ] |
| `/docs`, `/metrics` снаружи | 404 | [ЗАПОЛНИТЬ] |
| Регистрация, вход, каталог, библиотека, оценка, рекомендации | работают | [ЗАПОЛНИТЬ] |
| `deploy/restore.sh --test` | успешно, время зафиксировано | [ЗАПОЛНИТЬ] |
| Откат `deploy.sh --rollback` | выполняется, health OK | [ЗАПОЛНИТЬ] |
