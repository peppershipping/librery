#!/usr/bin/env bash
# Продление сертификата Let's Encrypt (запускать из cron раз в сутки: см. deploy/crontab.example).
# certbot продлевает сертификат только когда до окончания остаётся < 30 дней.
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm \
  -v "$PWD/certbot/conf:/etc/letsencrypt" -v "$PWD/certbot/www:/var/www/certbot" \
  certbot/certbot renew --webroot -w /var/www/certbot --quiet
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T nginx nginx -s reload
