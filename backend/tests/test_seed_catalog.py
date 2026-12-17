"""Демо-каталог: ровно 100 книг, три вида литературы, идемпотентная догрузка."""

from collections import Counter

import pytest
from sqlalchemy import func, select

from app import models
from app.config import get_settings
from app.seed_data import BOOKS
from app.services import bootstrap

pytestmark = pytest.mark.db


def test_seed_data_has_100_unique_books_in_three_kinds():
    assert len(BOOKS) == 100
    assert len({(t.lower(), tuple(a)) for t, a, *_ in BOOKS}) == 100
    kinds = Counter(row[5] for row in BOOKS)
    assert set(kinds) == {"fiction", "scientific", "applied"}
    assert all(count >= 15 for count in kinds.values())
    for title, authors, genres, year, description, _ in BOOKS:
        assert title and authors and genres and description and 1 <= year <= 2100


def test_seed_loads_catalog_and_is_idempotent(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "seed_demo_data", True)
    bootstrap.seed_demo_books(db_session)
    count = lambda: db_session.scalar(select(func.count()).select_from(models.Book))  # noqa: E731
    assert count() == 100
    bootstrap.seed_demo_books(db_session)
    assert count() == 100


def test_seed_tops_up_an_existing_partial_catalog_and_fixes_kind(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "seed_demo_data", True)
    bootstrap.seed_demo_books(db_session)
    # имитируем старую базу: часть книг удалена, у «Чистого кода» вид сброшен
    db_session.execute(models.Book.__table__.delete().where(models.Book.id <= 77))
    db_session.execute(
        models.Book.__table__.update().where(models.Book.title == "Чистый код").values(kind="fiction")
    )
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(models.Book)) == 23
    bootstrap.seed_demo_books(db_session)
    assert db_session.scalar(select(func.count()).select_from(models.Book)) == 100
    assert db_session.scalar(select(models.Book.kind).where(models.Book.title == "Чистый код")) == "applied"


def test_seeded_books_are_searchable_by_kind(db_session, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "seed_demo_data", True)
    bootstrap.seed_demo_books(db_session)
    body = client.get("/api/v1/books", params={"kind": "scientific", "limit": 100}).json()
    assert body["total"] == 21
    assert client.get("/api/v1/books", params={"q": "Хокинг"}).json()["total"] >= 1
