#!/usr/bin/env bash
# Резервная копия PostgreSQL (ТЗ 14.3, 16.4, 25.5): pg_dump в формате custom, хранение 7 дней.
#   bash deploy/backup.sh
# Переменные (необязательные):
#   BACKUP_DIR=backups          каталог копий
#   RETENTION_DAYS=7            срок хранения
#   BACKUP_GPG_RECIPIENT=...    если задан — копия шифруется gpg (ключ получателя должен быть импортирован)
#   S3_URI=s3://bucket/path     если задан — копия отправляется через aws cli (S3-совместимое хранилище;
#                               для не-AWS добавьте AWS_ENDPOINT_URL)
# Копия на том же сервере не защищает от потери VPS — внешнюю копию (S3_URI) настройте обязательно.
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE="${COMPOSE:-docker compose -f docker-compose.yml}"
DB_USER="${POSTGRES_USER:-biblioteka}"
DB_NAME="${POSTGRES_DB:-biblioteka}"
BACKUP_DIR="${BACKUP_DIR:-backups}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
umask 077
mkdir -p "$BACKUP_DIR"

FILE="${BACKUP_DIR}/${DB_NAME}_$(date +%Y-%m-%d_%H%M%S).dump"
$COMPOSE exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc >"$FILE"
[ -s "$FILE" ] || { echo "Пустая копия — ошибка pg_dump"; rm -f "$FILE"; exit 1; }
# быстрая проверка читаемости архива
$COMPOSE exec -T db pg_restore --list <"$FILE" >/dev/null

if [ -n "${BACKUP_GPG_RECIPIENT:-}" ]; then
  gpg --batch --yes --trust-model always -r "$BACKUP_GPG_RECIPIENT" -o "${FILE}.gpg" -e "$FILE"
  rm -f "$FILE"; FILE="${FILE}.gpg"
fi
if [ -n "${S3_URI:-}" ]; then
  aws s3 cp "$FILE" "${S3_URI%/}/$(basename "$FILE")"
fi

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name '*.dump' -o -name '*.dump.gpg' \) -mtime +"$RETENTION_DAYS" -delete
echo "Резервная копия: $FILE ($(du -h "$FILE" | cut -f1))"
