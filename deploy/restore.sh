#!/usr/bin/env bash
# Восстановление PostgreSQL из копии (ТЗ 16.4, 25.5).
#   bash deploy/restore.sh --test backups/biblioteka_....dump   # проверка: восстановить во ВРЕМЕННУЮ БД, посчитать
#                                                               # строки и удалить её; рабочие данные не затрагиваются
#   bash deploy/restore.sh --apply backups/biblioteka_....dump  # заменить рабочую БД (после подтверждения)
# Зашифрованную копию (.gpg) сначала расшифруйте:  gpg -o file.dump -d file.dump.gpg
set -euo pipefail
cd "$(dirname "$0")/.."

MODE="${1:-}"; FILE="${2:-}"
[ -f "$FILE" ] && { [ "$MODE" = "--test" ] || [ "$MODE" = "--apply" ]; } || { sed -n 2,7p "$0"; exit 1; }
COMPOSE="${COMPOSE:-docker compose -f docker-compose.yml}"
DB_USER="${POSTGRES_USER:-biblioteka}"
DB_NAME="${POSTGRES_DB:-biblioteka}"
psql_admin() { $COMPOSE exec -T db psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 "$@"; }

if [ "$MODE" = "--test" ]; then
  TMP="${DB_NAME}_restore_test"
  START=$(date +%s)
  psql_admin -c "DROP DATABASE IF EXISTS ${TMP}" -c "CREATE DATABASE ${TMP}"
  $COMPOSE exec -T db pg_restore -U "$DB_USER" -d "$TMP" --no-owner <"$FILE"
  echo "== Проверка целостности: число строк в основных таблицах =="
  $COMPOSE exec -T db psql -U "$DB_USER" -d "$TMP" -At -c \
    "SELECT 'users', count(*) FROM users UNION ALL SELECT 'books', count(*) FROM books UNION ALL SELECT 'user_books', count(*) FROM user_books UNION ALL SELECT 'ratings', count(*) FROM ratings"
  psql_admin -c "DROP DATABASE ${TMP}"
  echo "Тестовое восстановление успешно за $(( $(date +%s) - START )) с (запишите время в протокол)."
else
  read -r -p "Рабочая БД ${DB_NAME} будет ЗАМЕНЕНА. Остановите запись (docker compose stop backend). Продолжить? [yes/N] " ok
  [ "$ok" = "yes" ] || { echo "Отменено"; exit 1; }
  psql_admin -c "DROP DATABASE IF EXISTS ${DB_NAME}" -c "CREATE DATABASE ${DB_NAME}"
  $COMPOSE exec -T db pg_restore -U "$DB_USER" -d "$DB_NAME" --no-owner <"$FILE"
  echo "Восстановлено. Запустите backend и выполните smoke-тесты: docker compose start backend"
fi
