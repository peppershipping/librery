"""Отдельная роль БД для приложения с минимальными правами (ТЗ 14.3)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05 00:00:00

Зачем: приложение не должно владеть схемой. Миграции выполняет владелец БД
(MIGRATION_DATABASE_URL), а во время работы backend подключается ролью app_user,
у которой есть только DML (SELECT/INSERT/UPDATE/DELETE) и использование
последовательностей. Если эту роль скомпрометируют (например, через SQL-инъекцию),
она не сможет ни удалить таблицы, ни изменить схему, ни тронуть alembic_version.

Включается переменной окружения APP_DB_PASSWORD. Без неё миграция ничего не делает
(режим разработки, где приложение работает под владельцем БД). Имя роли — APP_DB_USER
(по умолчанию app_user).
"""

import os

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _user() -> str:
    return os.environ.get("APP_DB_USER", "app_user")


def _fmt(conn, template: str, **params) -> str:
    """Собирает SQL с безопасным квотированием идентификаторов (%I) и литералов (%L) на стороне PostgreSQL."""
    names = sorted(params)
    args = ", ".join(f"CAST(:{n} AS text)" for n in names)
    return conn.execute(sa.text(f"SELECT format('{template}', {args})"), params).scalar_one()


def _run(conn, statement: str) -> None:
    """Выполняет готовый SQL. Знак % удваивается: драйвер psycopg иначе принял бы его за плейсхолдер
    и исказил бы пароль (или упал на значении вроде 'p%w0rd')."""
    conn.exec_driver_sql(statement.replace("%", "%%"))


def upgrade() -> None:
    password = os.environ.get("APP_DB_PASSWORD")
    if not password:
        return
    conn = op.get_bind()
    user = _user()

    exists = conn.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": user}).scalar()
    if exists:
        _run(conn, _fmt(conn, "ALTER ROLE %1$I WITH LOGIN PASSWORD %2$L", a=user, b=password))
    else:
        _run(conn, _fmt(conn, "CREATE ROLE %1$I LOGIN PASSWORD %2$L NOSUPERUSER NOCREATEDB NOCREATEROLE", a=user, b=password))

    statements = [
        "GRANT CONNECT ON DATABASE %2$I TO %1$I",
        "GRANT USAGE ON SCHEMA public TO %1$I",
        "REVOKE CREATE ON SCHEMA public FROM %1$I",
        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO %1$I",
        "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO %1$I",
        # таблицы и последовательности, которые появятся в следующих миграциях, получают те же права
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO %1$I",
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO %1$I",
        # служебная таблица Alembic приложению не нужна
        "REVOKE ALL ON alembic_version FROM %1$I",
    ]
    db_name = conn.execute(sa.text("SELECT current_database()")).scalar_one()
    for template in statements:
        _run(conn, _fmt(conn, template, a=user, b=db_name))


def downgrade() -> None:
    conn = op.get_bind()
    user = _user()
    if conn.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": user}).scalar():
        _run(conn, _fmt(conn, "DROP OWNED BY %1$I", a=user))
        _run(conn, _fmt(conn, "DROP ROLE %1$I", a=user))
