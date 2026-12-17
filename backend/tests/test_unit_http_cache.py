"""ETag и условные запросы (ТЗ №23, п. 8.2, клиентское кэширование)."""

from decimal import Decimal
from enum import Enum

from app.http_cache_core import cache_control, make_etag, matches


class Status(Enum):
    read = "read"


def test_same_data_gives_same_etag_regardless_of_key_order():
    assert make_etag({"a": 1, "b": [1, 2]}) == make_etag({"b": [1, 2], "a": 1})


def test_changed_data_changes_etag():
    assert make_etag({"items": [1, 2]}) != make_etag({"items": [1, 3]})


def test_etag_supports_enum_and_decimal_values():
    first = make_etag({"status": Status.read, "rating": Decimal("8.7")})
    assert first == make_etag({"status": "read", "rating": 8.7})
    assert first.startswith('W/"') and first.endswith('"')


def test_if_none_match_matching():
    tag = make_etag({"x": 1})
    assert matches(tag, tag)
    assert matches(f'W/"other", {tag}', tag)   # список тегов
    assert matches("*", tag)
    assert not matches('W/"other"', tag)
    assert not matches(None, tag) and not matches("", tag)


def test_cache_control_public_vs_private():
    assert cache_control(True, 30) == "public, max-age=30"
    assert cache_control(False, 30) == "private, no-cache"  # персональные данные в общий кэш не попадают
