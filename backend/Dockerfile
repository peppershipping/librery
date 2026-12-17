FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Минимум привилегий (ТЗ №22, п. 7.2): приложение запускается от системного пользователя app, не от root
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --chown=app:app . .
# На случай, если файлы редактировались в Windows (CRLF сломал бы sh-скрипт)
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh

USER app

EXPOSE 8000

CMD ["./start.sh"]
