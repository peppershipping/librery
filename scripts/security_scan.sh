#!/usr/bin/env bash
# Проверка уязвимостей (ТЗ №22, п. 7.3). Нужен Docker и интернет. Результаты ничего не меняют в проекте.
#   bash scripts/security_scan.sh
# Те же команды можно выполнить по отдельности в PowerShell.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "== Python: зависимости (pip-audit) и анализ кода (bandit) =="
docker compose run --rm --no-deps backend sh -c "pip install -q pip-audit bandit && pip-audit -r requirements.txt; bandit -q -r app"

echo; echo "== JavaScript: зависимости (npm audit) =="
docker run --rm -v "$PWD/frontend:/app" -w /app node:20-alpine sh -c "npm install --no-audit --no-fund >/dev/null 2>&1; npm audit --omit=dev"

echo; echo "== Динамическое сканирование (OWASP ZAP baseline) — приложение должно быть запущено на :8080 =="
docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://host.docker.internal:8080 || true

echo; echo "Занесите найденное в таблицу в docs/upgrade/06-security.md (описание, уровень, исправление, повторная проверка)."
