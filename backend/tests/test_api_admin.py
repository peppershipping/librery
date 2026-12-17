"""Панель администратора: статистика, пользователи и роли, изменение и удаление книг."""

import pytest

pytestmark = pytest.mark.db

ADMIN_PATHS = [
    ("get", "/api/v1/admin/stats", None),
    ("get", "/api/v1/admin/users", None),
    ("patch", "/api/v1/admin/users/1", {"role": "admin"}),
    ("get", "/api/v1/admin/books/1/usage", None),
    ("patch", "/api/v1/admin/books/1", {"title": "X"}),
    ("delete", "/api/v1/admin/books/1", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ADMIN_PATHS)
def test_admin_routes_are_closed_to_guests_and_users(client, user_headers, method, path, body):
    call = getattr(client, method)
    kwargs = {"json": body} if body is not None else {}
    assert call(path, **kwargs).status_code == 401
    assert call(path, headers=user_headers, **kwargs).status_code == 403


def test_stats_counts_everything(client, admin_headers, make_book, make_user, add_read_book):
    book = make_book(kind="scientific")
    make_book(kind="applied")
    add_read_book(make_user("anna"), book["id"], plot=9, characters=9, style=9)
    s = client.get("/api/v1/admin/stats", headers=admin_headers).json()
    assert s["users_total"] == 2 and s["admins_total"] == 1
    assert s["books_total"] == 2
    assert s["books_by_kind"] == {"fiction": 0, "scientific": 1, "applied": 1}
    assert s["library_entries"] == 1 and s["ratings_total"] == 1 and s["avg_rating"] == 9.0
    assert s["new_users_7d"] == 2


def test_users_list_search_filter_and_counts(client, admin_headers, make_user, make_book, add_read_book):
    anna = make_user("anna")
    make_user("boris")
    add_read_book(anna, make_book()["id"])
    body = client.get("/api/v1/admin/users", headers=admin_headers).json()
    assert body["total"] == 3 and body["limit"] == 20
    by_name = {u["username"]: u for u in body["items"]}
    assert by_name["anna"]["library_count"] == 1 and by_name["anna"]["ratings_count"] == 1
    assert by_name["boris"]["library_count"] == 0
    assert "password_hash" not in by_name["anna"]
    found = client.get("/api/v1/admin/users", headers=admin_headers, params={"q": "BOR"}).json()
    assert [u["username"] for u in found["items"]] == ["boris"]
    admins = client.get("/api/v1/admin/users", headers=admin_headers, params={"role": "admin"}).json()
    assert [u["username"] for u in admins["items"]] == ["root"]
    assert client.get("/api/v1/admin/users", headers=admin_headers, params={"role": "king"}).status_code == 422


def test_role_change_takes_effect_immediately_in_both_directions(client, admin_headers, make_user, db_session):
    from app import models

    anna = make_user("anna")
    payload = {"title": "Новая", "authors": ["А"]}
    assert client.post("/api/v1/books", json=payload, headers=anna).status_code == 403
    anna_id = db_session.query(models.User).filter_by(username="anna").one().id

    r = client.patch(f"/api/v1/admin/users/{anna_id}", json={"role": "admin"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert client.post("/api/v1/books", json=payload, headers=anna).status_code == 201  # тот же токен

    r = client.patch(f"/api/v1/admin/users/{anna_id}", json={"role": "user"}, headers=admin_headers)
    assert r.json()["role"] == "user"
    assert client.get("/api/v1/admin/stats", headers=anna).status_code == 403  # понижение — сразу


def test_admin_cannot_change_own_role_and_unknown_user_is_404(client, admin_headers, db_session):
    from app import models

    root_id = db_session.query(models.User).filter_by(username="root").one().id
    assert client.patch(f"/api/v1/admin/users/{root_id}", json={"role": "user"}, headers=admin_headers).status_code == 409
    assert client.patch("/api/v1/admin/users/99999", json={"role": "user"}, headers=admin_headers).status_code == 404
    assert client.patch(f"/api/v1/admin/users/{root_id}", json={"role": "owner"}, headers=admin_headers).status_code == 422


def test_update_book_changes_fields_authors_genres_and_search(client, admin_headers, make_book):
    book = make_book(title="Старое название", authors=("Иванов",), genres=("Драма",))
    r = client.patch(
        f"/api/v1/admin/books/{book['id']}",
        headers=admin_headers,
        json={
            "title": "Квантовая механика",
            "kind": "scientific",
            "authors": ["Фейнман", "Лейтон"],
            "genres": ["Физика"],
            "publication_year": 1963,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["title"] == "Квантовая механика" and body["kind"] == "scientific"
    assert sorted(body["authors"]) == ["Лейтон", "Фейнман"] and body["genres"] == ["Физика"]
    assert body["publication_year"] == 1963 and body["description"] == "Описание книги"  # не тронуто
    assert client.get("/api/v1/books/search", params={"q": "Фейнман"}).json()["total"] == 1
    assert client.get("/api/v1/books/search", params={"q": "Иванов"}).json()["total"] == 0
    assert client.get("/api/v1/books", params={"kind": "scientific"}).json()["total"] == 1


def test_update_book_validation_and_conflicts(client, admin_headers, make_book):
    first = make_book(title="Первая", authors=("А",))
    second = make_book(title="Вторая", authors=("Б",))
    url = f"/api/v1/admin/books/{second['id']}"
    assert client.patch(url, headers=admin_headers, json={}).status_code == 422
    assert client.patch(url, headers=admin_headers, json={"title": "  "}).status_code == 422
    assert client.patch(url, headers=admin_headers, json={"kind": "poetry"}).status_code == 422
    assert client.patch(url, headers=admin_headers, json={"publication_year": 0}).status_code == 422
    # совпадение названия и авторов с другой книгой — 409
    assert client.patch(url, headers=admin_headers, json={"title": "Первая", "authors": ["А"]}).status_code == 409
    # то же название, но другие авторы — можно; книга не конфликтует сама с собой
    assert client.patch(url, headers=admin_headers, json={"title": "Первая"}).status_code == 200
    assert client.patch(url, headers=admin_headers, json={"title": "Первая"}).status_code == 200
    assert client.patch("/api/v1/admin/books/99999", headers=admin_headers, json={"title": "X"}).status_code == 404
    assert first["id"] != second["id"]


def test_delete_book_cascades_but_keeps_other_books_and_users(client, admin_headers, make_book, make_user, add_read_book):
    book, keep = make_book(title="Удаляемая"), make_book(title="Остаётся")
    anna = make_user("anna")
    add_read_book(anna, book["id"])
    add_read_book(anna, keep["id"])
    usage = client.get(f"/api/v1/admin/books/{book['id']}/usage", headers=admin_headers).json()
    assert usage == {"library_entries": 1, "ratings": 1}

    assert client.delete(f"/api/v1/admin/books/{book['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/v1/books/{book['id']}").status_code == 404
    assert client.get(f"/api/v1/admin/books/{book['id']}/usage", headers=admin_headers).status_code == 404
    lib = client.get("/api/v1/library", headers=anna).json()
    assert lib["total"] == 1 and lib["items"][0]["book_id"] == keep["id"]
    assert client.get("/api/v1/library/stats", headers=anna).json()["ratings_count"] == 1
    assert client.delete(f"/api/v1/admin/books/{book['id']}", headers=admin_headers).status_code == 404
