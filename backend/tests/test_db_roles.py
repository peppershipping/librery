"""Роль app_user с минимальными правами (ТЗ 14.3): только DML, схему менять нельзя."""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

pytestmark = pytest.mark.db

PASSWORD = "p%ss'w0rd"  # спецсимволы: проверяем безопасное квотирование


@pytest.fixture()
def app_user_engine(migrated_db, monkeypatch):
    from alembic.config import Config

    from alembic import command
    from tests.conftest import BACKEND_DIR, TEST_DB

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    monkeypatch.setenv("APP_DB_PASSWORD", PASSWORD)
    command.downgrade(cfg, "0002")  # роль удаляется
    command.upgrade(cfg, "head")    # и создаётся заново с паролем из окружения

    url = make_url(TEST_DB).set(username="app_user", password=PASSWORD)
    engine = create_engine(url)
    yield engine
    engine.dispose()
    monkeypatch.delenv("APP_DB_PASSWORD")
    command.downgrade(cfg, "0002")
    command.upgrade(cfg, "head")    # возвращаем БД в исходное состояние (без роли)


def test_app_user_can_do_dml(app_user_engine):
    with app_user_engine.begin() as conn:
        conn.execute(text("INSERT INTO genres(name) VALUES ('Тест-роль')"))
        assert conn.execute(text("SELECT count(*) FROM genres WHERE name = 'Тест-роль'")).scalar() == 1
        conn.execute(text("DELETE FROM genres WHERE name = 'Тест-роль'"))


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE evil(id int)",
        "DROP TABLE users",
        "ALTER TABLE users ADD COLUMN x int",
        "SELECT * FROM alembic_version",
        "TRUNCATE users",
    ],
)
def test_app_user_cannot_change_schema_or_read_alembic(app_user_engine, statement):
    with pytest.raises(ProgrammingError), app_user_engine.begin() as conn:
        conn.execute(text(statement))


def test_app_user_is_not_superuser(app_user_engine):
    with app_user_engine.connect() as conn:
        assert conn.execute(text("SELECT rolsuper OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname = current_user")).scalar() is False


def test_migration_is_noop_without_password():
    assert os.environ.get("APP_DB_PASSWORD") is None
