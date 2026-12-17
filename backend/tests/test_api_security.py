"""
Безопасность и кэширование (ТЗ №20 п. 5.4, №22 п. 7.3, №23). Нужен PostgreSQL (см. conftest).
Проверяет: блокировку подбора пароля, политику паролей, подделку JWT, инъекции, заголовки кэша, ETag.
"""

import base64
import json
import time

import pytest
from jose import jwt

from .conftest import login, register

pytestmark = pytest.mark.db


# ------------------------------ пароли и вход -------------------------------


@pytest.mark.parametrize(
    "password",
    ["abcdefgh", "12345678", "Password1", "qwerty123", "annaanna1"],  # только буквы | только цифры | из чёрного списка | содержит имя
)
def test_weak_passwords_are_rejected(client, password):
    r = client.post("/api/v1/auth/register", json={"username": "anna", "email": "a@example.com", "password": password})
    assert r.status_code == 422


def test_strong_password_is_accepted(client):
    assert register(client).status_code == 201


def test_brute_force_triggers_temporary_lockout(client, monkeypatch):
    from app.config import get_settings

    register(client)
    monkeypatch.setattr(get_settings(), "lockout_max_failures", 3)
    codes = [login(client, password=f"wrong-{i}").status_code for i in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    # даже верный пароль не принимается, пока действует блокировка
    blocked = login(client)
    assert blocked.status_code == 429 and "retry-after" in blocked.headers


def test_lockout_does_not_depend_on_user_existence(client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "lockout_max_failures", 2)
    codes = [login(client, name="ghost", password="whatever1").status_code for _ in range(3)]
    assert codes == [401, 401, 429]  # несуществующее имя блокируется так же — перебором не выяснить, кто зарегистрирован


def test_lockout_of_one_address_does_not_block_other_users(client, monkeypatch, make_user):
    from app.config import get_settings

    make_user("anna")
    make_user("boris")
    monkeypatch.setattr(get_settings(), "lockout_max_failures", 2)
    for _ in range(3):
        login(client, name="anna", password="wrong-pass1")
    assert login(client, name="boris").status_code == 200  # ограничение по паре (имя, IP), а не глобальное


def test_successful_login_clears_failure_counter(client, monkeypatch):
    from app.config import get_settings

    register(client)
    monkeypatch.setattr(get_settings(), "lockout_max_failures", 3)
    login(client, password="wrong-1x")
    login(client, password="wrong-2x")
    assert login(client).status_code == 200  # успех сбрасывает счётчик
    assert [login(client, password=f"bad-{i}x").status_code for i in range(2)] == [401, 401]


@pytest.mark.parametrize("evil", ["' OR '1'='1", "admin'--", "anna' OR 1=1 --", '"; DROP TABLE users; --'])
def test_sql_injection_in_login_gives_401_not_500(client, evil):
    register(client)
    r = client.post("/api/v1/auth/login", json={"username": evil, "password": evil})
    assert r.status_code == 401


# ------------------------------ подделка токенов -----------------------------


def _forge(payload: dict, secret: str | None = None) -> str:
    from app.config import get_settings

    return jwt.encode(payload, secret or get_settings().jwt_secret_key, algorithm="HS256")


def _claims(user_id, **extra):
    now = int(time.time())
    return {"sub": str(user_id), "type": "access", "role": "user", "iat": now, "exp": now + 600, **extra}


def test_token_with_wrong_signature_is_rejected(client, user_headers):
    me = client.get("/api/v1/auth/me", headers=user_headers).json()
    forged = _forge(_claims(me["id"]), secret="not-the-real-secret")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_expired_token_is_rejected(client, user_headers):
    me = client.get("/api/v1/auth/me", headers=user_headers).json()
    expired = _forge(_claims(me["id"], exp=int(time.time()) - 10))
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_unsigned_alg_none_token_is_rejected(client, user_headers):
    me = client.get("/api/v1/auth/me", headers=user_headers).json()

    def b64(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64(_claims(me['id']))}."
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_refresh_token_cannot_be_used_as_access_token(client):
    register(client)
    tokens = login(client).json()
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert r.status_code == 401


def test_role_comes_from_database_not_from_token(client, user_headers):
    """Даже токен с подписью сервера и заявленной ролью admin не даёт прав: роль читается из БД."""
    me = client.get("/api/v1/auth/me", headers=user_headers).json()
    forged = _forge(_claims(me["id"], role="admin"))  # подписан настоящим ключом
    r = client.post("/api/v1/books", json={"title": "Взлом"}, headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 403


# ------------------------------ кэширование и объём ответов ------------------


def test_public_catalog_is_cacheable_for_guests_but_private_for_users(client, make_book, user_headers):
    make_book()
    guest = client.get("/api/v1/books")
    assert guest.headers["cache-control"] == "public, max-age=30"
    assert "etag" in guest.headers and "authorization" in guest.headers["vary"].lower()
    mine = client.get("/api/v1/books", headers=user_headers)
    assert mine.headers["cache-control"] == "private, no-cache"  # в ответе персональные поля


def test_etag_gives_304_without_body_when_data_unchanged(client, make_book):
    make_book()
    first = client.get("/api/v1/books")
    again = client.get("/api/v1/books", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304 and again.content == b""


def test_etag_changes_after_catalog_changes(client, make_book):
    make_book(title="Первая")
    old = client.get("/api/v1/books").headers["etag"]
    make_book(title="Вторая")
    refreshed = client.get("/api/v1/books", headers={"If-None-Match": old})
    assert refreshed.status_code == 200 and refreshed.headers["etag"] != old


def test_genres_are_publicly_cached_with_etag(client, make_book):
    make_book(genres=("Драма",))
    r = client.get("/api/v1/genres")
    assert r.headers["cache-control"] == "public, max-age=300"
    assert client.get("/api/v1/genres", headers={"If-None-Match": r.headers["etag"]}).status_code == 304


def test_catalog_list_omits_long_description_but_detail_has_it(client, make_book):
    book = make_book(description="Очень длинное описание " * 20)
    item = client.get("/api/v1/books").json()["items"][0]
    assert item["description"] is None  # уменьшаем объём ответа
    assert client.get(f"/api/v1/books/{book['id']}").json()["description"].startswith("Очень длинное")


def test_json_responses_are_compressed(client, make_book):
    for i in range(30):
        make_book(title=f"Книга для сжатия {i}", description="Описание " * 30)
    r = client.get("/api/v1/books", params={"limit": 100}, headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"


def test_cache_effectiveness_metric_is_exposed(client):
    client.get("/api/v1/books")
    assert "cache_operations_total" in client.get("/metrics").text
