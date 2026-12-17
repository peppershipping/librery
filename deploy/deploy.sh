#!/usr/bin/env bash
# Обновление production-версии (ТЗ 16.3, 25.6, 26.2). Запускается на сервере из корня проекта:
#   DEPLOY_REF=main bash deploy/deploy.sh          # выкатить ветку/тег/коммит
#   bash deploy/deploy.sh --rollback               # вернуться к предыдущей версии приложения
#
# Порядок: получить версию -> резервная копия БД -> сборка -> запуск (backend сам применяет
# миграции Alembic при старте, см. backend/start.sh) -> healthcheck -> при неудаче автоматический откат.
# ВАЖНО: откат возвращает КОД приложения. Схему БД он не откатывает: для «разрушительных» миграций
# нужен отдельный план (alembic downgrade или восстановление из копии — deploy/restore.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
STATE_DIR=".deploy"; mkdir -p "$STATE_DIR"
set -a; [ -f .env ] && . ./.env; set +a
: "${APP_DOMAIN:?Задайте APP_DOMAIN в .env}"
HEALTH_URL="${HEALTH_URL:-https://${APP_DOMAIN}/health}"

health() { curl --fail --silent --show-error --retry 12 --retry-delay 5 --retry-connrefused --max-time 10 "$HEALTH_URL" >/dev/null; }

release() {  # собрать и запустить текущий checkout
  $COMPOSE build
  $COMPOSE up -d --remove-orphans
  $COMPOSE ps
}

if [ "${1:-}" = "--rollback" ]; then
  PREV="$(cat "$STATE_DIR/previous_ref" 2>/dev/null || true)"
  [ -n "$PREV" ] || { echo "Нет сохранённой предыдущей версии"; exit 1; }
  echo "== Откат приложения к $PREV =="
  git checkout --quiet "$PREV"
  release
  health && echo "Откат выполнен, health OK" || { echo "Health не проходит и после отката — смотрите docker compose logs"; exit 1; }
  exit 0
fi

DEPLOY_REF="${DEPLOY_REF:-main}"
CURRENT="$(git rev-parse HEAD)"

echo "== 1. Получение версии ${DEPLOY_REF} =="
git fetch --prune --tags
git checkout --quiet "$DEPLOY_REF"
git pull --ff-only 2>/dev/null || true   # для тега/коммита pull не нужен
NEW="$(git rev-parse HEAD)"
echo "Было: ${CURRENT:0:10}  ->  станет: ${NEW:0:10}"

echo "== 2. Резервная копия БД перед миграциями =="
COMPOSE="$COMPOSE" bash deploy/backup.sh

echo "== 3. Сборка и запуск (миграции применяются при старте backend) =="
echo "$CURRENT" >"$STATE_DIR/previous_ref"
release

echo "== 4. Проверка работоспособности: ${HEALTH_URL} =="
if health; then
  echo "$NEW" >"$STATE_DIR/current_ref"
  echo "Выпуск ${NEW:0:10} успешен"
else
  echo "Health не прошёл — автоматический откат к ${CURRENT:0:10}" >&2
  git checkout --quiet "$CURRENT"
  release
  health || echo "Health не проходит и после отката — требуется ручное вмешательство" >&2
  exit 1
fi
