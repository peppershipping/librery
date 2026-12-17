"""Вид литературы книги: художественная / научная / прикладная

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-17 00:00:00

От вида зависят названия трёх критериев оценки (app/criteria.py); колонки ratings не меняются.
Существующие книги получают значение по умолчанию 'fiction'; сидер при запуске уточняет вид
книг демо-каталога.
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE books ADD COLUMN kind VARCHAR(20) NOT NULL DEFAULT 'fiction'")
    op.execute("ALTER TABLE books ADD CONSTRAINT books_kind_check CHECK (kind IN ('fiction','scientific','applied'))")
    op.execute("CREATE INDEX idx_books_kind ON books(kind)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_books_kind")
    op.execute("ALTER TABLE books DROP CONSTRAINT IF EXISTS books_kind_check")
    op.execute("ALTER TABLE books DROP COLUMN IF EXISTS kind")
