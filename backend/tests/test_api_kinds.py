"""Виды литературы: фильтры каталога/библиотеки и названия критериев оценки (научная, прикладная, художественная)."""

import pytest

from app.criteria import BOOK_KINDS, CRITERIA_LABELS, criteria_for

pytestmark = pytest.mark.db


def test_criteria_labels_match_the_spec_for_each_kind():
    assert list(CRITERIA_LABELS) == list(BOOK_KINDS)
    assert criteria_for("scientific") == {
        "plot": "Глубина и достоверность",
        "characters": "Доступность изложения",
        "style": "Новизна",
    }
    assert criteria_for("applied") == {
        "plot": "Практическая польза",
        "characters": "Структура и подача",
        "style": "Актуальность",
    }
    assert criteria_for("fiction")["plot"] == "Сюжет"
    assert criteria_for(None) == criteria_for("fiction")  # неизвестный вид -> художественная


def test_catalog_filter_by_kind(client, make_book):
    make_book(title="Роман", kind="fiction")
    make_book(title="Монография", kind="scientific")
    make_book(title="Руководство", kind="applied")
    for kind, title in (("fiction", "Роман"), ("scientific", "Монография"), ("applied", "Руководство")):
        items = client.get("/api/v1/books", params={"kind": kind}).json()["items"]
        assert [i["title"] for i in items] == [title]
        assert items[0]["kind"] == kind
    assert client.get("/api/v1/books").json()["total"] == 3


def test_search_combines_kind_with_text_query(client, make_book):
    make_book(title="Алгоритмы науки", kind="scientific", description="алгоритмы и анализ")
    make_book(title="Алгоритмы на практике", kind="applied", description="алгоритмы для работы")
    items = client.get("/api/v1/books/search", params={"q": "алгоритмы", "kind": "applied"}).json()["items"]
    assert [i["title"] for i in items] == ["Алгоритмы на практике"]


def test_invalid_kind_gives_422(client, admin_headers):
    assert client.get("/api/v1/books", params={"kind": "poetry"}).status_code == 422
    r = client.post("/api/v1/books", json={"title": "X", "kind": "poetry"}, headers=admin_headers)
    assert r.status_code == 422


def test_book_kind_defaults_to_fiction(client, admin_headers):
    r = client.post("/api/v1/books", json={"title": "Без вида"}, headers=admin_headers)
    assert r.status_code == 201 and r.json()["kind"] == "fiction"


@pytest.mark.parametrize("kind", BOOK_KINDS)
def test_book_detail_returns_criteria_names_for_its_kind(client, make_book, kind):
    book = make_book(kind=kind)
    detail = client.get(f"/api/v1/books/{book['id']}").json()
    assert detail["kind"] == kind
    assert detail["criteria"] == CRITERIA_LABELS[kind]
    assert detail["avg_criteria"] is None  # оценок ещё нет


def test_average_per_criterion_across_readers(client, make_book, make_user, add_read_book):
    book = make_book(kind="scientific")
    add_read_book(make_user("anna"), book["id"], plot=10, characters=6, style=8)
    add_read_book(make_user("boris"), book["id"], plot=8, characters=8, style=7)
    detail = client.get(f"/api/v1/books/{book['id']}").json()
    assert detail["avg_criteria"] == {"plot": 9.0, "characters": 7.0, "style": 7.5}


def test_scientific_and_applied_ratings_use_the_same_scale_and_mean(client, make_book, user_headers, add_read_book):
    for kind in ("scientific", "applied"):
        book = make_book(kind=kind)
        add_read_book(user_headers, book["id"], plot=9, characters=9, style=8)
        r = client.get(f"/api/v1/books/{book['id']}/rating", headers=user_headers)
        assert r.json()["total"] == 8.7
        assert client.post(
            f"/api/v1/books/{book['id']}/rating", headers=user_headers, json={"plot": 0, "characters": 5, "style": 5}
        ).status_code == 422


def test_library_filter_by_kind(client, make_book, user_headers):
    ids = {k: make_book(title=f"Книга {k}", kind=k)["id"] for k in BOOK_KINDS}
    for book_id in ids.values():
        assert client.post("/api/v1/library", json={"book_id": book_id}, headers=user_headers).status_code == 201
    page = client.get("/api/v1/library", params={"kind": "applied"}, headers=user_headers).json()
    assert page["total"] == 1 and page["items"][0]["book_id"] == ids["applied"]
    assert client.get("/api/v1/library", headers=user_headers).json()["total"] == 3
