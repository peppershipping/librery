"""Индексы для оптимизации (ТЗ №23, п. 8.3): поиск по подстроке и список библиотеки

Revision ID: 0002
Revises: 0001
Create Date: 2025-02-01 00:00:00

Зачем:
  * Поиск делает  title ILIKE '%текст%'  и  authors.name ILIKE '%текст%'. Обычный B-tree-индекс
    такой шаблон не ускоряет (поиск идёт по подстроке, а не по началу строки) — PostgreSQL
    читает всю таблицу. Триграммный GIN-индекс (расширение pg_trgm) ускоряет именно такие запросы.
  * Список библиотеки фильтруется по пользователю и статусу и сортируется по дате добавления —
    составной индекс (user_id, status, added_at DESC) покрывает этот запрос целиком.
Проверка эффекта: docs/upgrade/db/explain_checks.sql и scripts/bench_search.py.
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPGRADE_SQL = [
    # pg_trgm входит в стандартную поставку PostgreSQL и считается «доверенным» расширением (PG 13+):
    # его может создать владелец базы без прав суперпользователя
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    "CREATE INDEX idx_books_title_trgm ON books USING GIN (title gin_trgm_ops)",
    "CREATE INDEX idx_authors_name_trgm ON authors USING GIN (name gin_trgm_ops)",
    "CREATE INDEX idx_user_books_user_status_added ON user_books (user_id, status, added_at DESC)",
]

DOWNGRADE_SQL = [
    "DROP INDEX IF EXISTS idx_user_books_user_status_added",
    "DROP INDEX IF EXISTS idx_authors_name_trgm",
    "DROP INDEX IF EXISTS idx_books_title_trgm",
    # расширение pg_trgm не удаляем: им могут пользоваться другие объекты базы
]


def upgrade() -> None:
    for statement in UPGRADE_SQL:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_SQL:
        op.execute(statement)
