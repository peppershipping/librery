#!/usr/bin/env bash
# Первичный выпуск сертификата Let's Encrypt (ТЗ 16.4, 25.4). Запускать из корня проекта на сервере.
# Нужны: домен с A-записью на IP сервера, открытые 80/443, файл .env с APP_DOMAIN и POSTGRES_PASSWORD.
#   LE_EMAIL=you@example.com bash deploy/init-letsencrypt.sh
# Пока нет сертификата, nginx не стартует (ссылается на файлы сертификата), поэтому сначала
# создаётся временный самоподписанный, затем nginx поднимается, и выпускается настоящий.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; . ./.env; set +a
: "${APP_DOMAIN:?Задайте APP_DOMAIN в .env}"
: "${LE_EMAIL:?Укажите e-mail для уведомлений: LE_EMAIL=you@example.com}"
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
LIVE="certbot/conf/live/${APP_DOMAIN}"

mkdir -p "$LIVE" certbot/www
if [ ! -f "$LIVE/fullchain.pem" ] || openssl x509 -in "$LIVE/fullchain.pem" -noout -issuer | grep -q "CN *= *localhost"; then
  echo "== Временный сертификат, чтобы nginx мог запуститься =="
  openssl req -x509 -nodes -newkey rsa:2048 -days 1 -keyout "$LIVE/privkey.pem" -out "$LIVE/fullchain.pem" -subj "/CN=localhost"
fi

echo "== Запуск стека =="
$COMPOSE up -d --build

echo "== Выпуск сертификата для ${APP_DOMAIN} =="
rm -rf "certbot/conf/live/${APP_DOMAIN}" "certbot/conf/archive/${APP_DOMAIN}" "certbot/conf/renewal/${APP_DOMAIN}.conf"
docker run --rm \
  -v "$PWD/certbot/conf:/etc/letsencrypt" -v "$PWD/certbot/www:/var/www/certbot" \
  certbot/certbot certonly --webroot -w /var/www/certbot \
  -d "$APP_DOMAIN" --email "$LE_EMAIL" --agree-tos --no-eff-email --non-interactive

$COMPOSE exec nginx nginx -s reload
echo "Готово: https://${APP_DOMAIN}"
