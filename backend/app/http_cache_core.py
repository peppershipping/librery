"""
HTTP-кэширование (ТЗ №23, п. 8.2 «клиентское кэширование»): ETag и условные запросы.
Чистая логика — без FastAPI, поэтому проверяется обычными модульными тестами.
"""

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from enum import Enum


def _default(value):
    if hasattr(value, "model_dump"):  # объект Pydantic
        return value.model_dump(mode="json")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def make_etag(data) -> str:
    """Слабый ETag по содержимому ответа: одинаковые данные — одинаковый тег."""
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=_default)
    return 'W/"' + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32] + '"'


def matches(if_none_match: str | None, etag: str) -> bool:
    """Совпадает ли ETag с заголовком If-None-Match (список тегов или «*»)."""
    if not if_none_match:
        return False
    tags = [t.strip() for t in if_none_match.split(",")]
    return "*" in tags or etag in tags


def cache_control(is_public: bool, max_age: int) -> str:
    """
    Публичные данные для анонимов можно держать в кэше браузера/CDN на max_age секунд;
    ответы с персональными полями — только в приватном кэше и с обязательной перепроверкой.
    """
    return f"public, max-age={max_age}" if is_public else "private, no-cache"
