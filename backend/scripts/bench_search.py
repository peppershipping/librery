"""
Замер оптимизации SQL (ТЗ №23, п. 8.1 и 8.3): сравнение «до» и «после» индексов миграции 0002.

Что делает:
  1. заполняет ОТДЕЛЬНУЮ тестовую БД синтетическими данными (книги, авторы, жанры, библиотека);
  2. убирает индексы миграции 0002 и замеряет запросы (вариант «до»);
  3. создаёт индексы, обновляет статистику и замеряет те же запросы (вариант «после»);
  4. печатает таблицу (медиана и p95, мс) и сохраняет планы EXPLAIN ANALYZE в bench_explain.txt.

ВНИМАНИЕ: скрипт очищает таблицы! Он запускается только если имя БД содержит «bench».

Запуск (PowerShell, из корня проекта):
  docker compose up -d db
  docker compose exec db psql -U biblioteka -c "CREATE DATABASE biblioteka_bench"
  docker compose run --rm --no-deps -e DATABASE_URL=postgresql+psycopg://biblioteka:biblioteka@db:5432/biblioteka_bench backend sh -c "alembic upgrade head && python scripts/bench_search.py 50000 15"
Аргументы: число книг (по умолчанию 50000) и число повторов каждого замера (по умолчанию 15).
"""

import statistics
import sys
import time

from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from app.database import SessionLocal, engine
from app.models import Book, Rating, ReadingStatus, UserBook
from app.services import books as books_service

N_BOOKS = int(sys.argv[1]) if len(sys.argv) > 1 else 50_000
REPEATS = int(sys.argv[2]) if len(sys.argv) > 2 else 15
LIBRARY_SIZE = min(5_000, N_BOOKS)

INDEXES = {
    "idx_books_title_trgm": "CREATE INDEX idx_books_title_trgm ON books USING GIN (title gin_trgm_ops)",
    "idx_authors_name_trgm": "CREATE INDEX idx_authors_name_trgm ON authors USING GIN (name gin_trgm_ops)",
    "idx_user_books_user_status_added": "CREATE INDEX idx_user_books_user_status_added ON user_books (user_id, status, added_at DESC)",
}

WORDS = ["лес", "море", "город", "ночь", "путь", "звезда", "река", "дом", "ветер", "огонь", "тень", "мир", "золото", "сон", "гора", "остров"]


def seed() -> int:
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users, books, authors, genres, rating_audit RESTART IDENTITY CASCADE"))
        words = "ARRAY[" + ",".join(f"'{w}'" for w in WORDS) + "]"
        conn.execute(text(f"""
            INSERT INTO books (title, description, publication_year)
            SELECT initcap({words}[1 + (g % {len(WORDS)})]) || ' ' || {words}[1 + ((g * 7) % {len(WORDS)})] || ' №' || g,
                   'Описание книги ' || g || ' ' || {words}[1 + ((g * 3) % {len(WORDS)})],
                   1900 + (g % 120)
            FROM generate_series(1, :n) g"""), {"n": N_BOOKS})
        authors = max(100, N_BOOKS // 20)
        conn.execute(text("INSERT INTO authors (name) SELECT 'Автор ' || g FROM generate_series(1, :m) g"), {"m": authors})
        conn.execute(text("INSERT INTO genres (name) SELECT 'Жанр ' || g FROM generate_series(1, 12) g"))
        conn.execute(text("""
            INSERT INTO book_authors (book_id, author_id)
            SELECT b.id, a.id FROM books b
            JOIN (SELECT id, row_number() OVER (ORDER BY id) AS rn FROM authors) a ON a.rn = (b.id % :m) + 1"""), {"m": authors})
        conn.execute(text("""
            INSERT INTO book_genres (book_id, genre_id)
            SELECT b.id, g.id FROM books b
            JOIN (SELECT id, row_number() OVER (ORDER BY id) AS rn FROM genres) g ON g.rn = (b.id % 12) + 1"""))
        conn.execute(text("""
            UPDATE books SET search_vector =
                setweight(to_tsvector('russian', title), 'A') || setweight(to_tsvector('russian', coalesce(description, '')), 'C')"""))
        conn.execute(text("INSERT INTO users (username, email, password_hash) VALUES ('bench', 'bench@example.com', 'x')"))
        conn.execute(text("""
            INSERT INTO user_books (user_id, book_id, status)
            SELECT 1, b.id, (ARRAY['want_to_read','in_progress','read'])[1 + (b.id % 3)]::reading_status
            FROM books b ORDER BY b.id LIMIT :k"""), {"k": LIBRARY_SIZE})
        conn.execute(text("ANALYZE"))
    return authors


def library_page(db):
    """Тот же запрос, что в GET /library (фильтр по статусу, сортировка по дате, страница 20)."""
    return db.scalars(
        select(UserBook)
        .join(Book, Book.id == UserBook.book_id)
        .outerjoin(Rating, Rating.user_book_id == UserBook.id)
        .where(UserBook.user_id == 1, UserBook.status == ReadingStatus.read)
        .options(selectinload(UserBook.book), selectinload(UserBook.rating))
        .order_by(UserBook.added_at.desc(), UserBook.id)
        .limit(20)
    ).all()


SCENARIOS = {
    "Поиск по подстроке в названии (q='лес')": lambda db: books_service.search_books(db, q="лес", limit=20),
    "Поиск по подстроке в имени автора (q='Автор 12')": lambda db: books_service.search_books(db, q="Автор 12", limit=20),
    "Каталог: первая страница, сортировка по названию": lambda db: books_service.search_books(db, limit=20),
    f"Моя библиотека ({LIBRARY_SIZE} записей): статус «Прочитано», страница 20": library_page,
}


def measure(fn) -> tuple[float, float]:
    times = []
    with SessionLocal() as db:
        fn(db)  # прогрев (кэш PostgreSQL, планы) не учитываем
        for _ in range(REPEATS):
            start = time.perf_counter()
            fn(db)
            times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return statistics.median(times), times[min(len(times) - 1, int(len(times) * 0.95))]


def run_phase(label: str) -> dict:
    print(f"\n== {label} ==")
    result = {}
    for name, fn in SCENARIOS.items():
        median, p95 = measure(fn)
        result[name] = (median, p95)
        print(f"  {median:8.2f} мс (медиана)  {p95:8.2f} мс (p95)  {name}")
    return result


def explain(f, title: str) -> None:
    f.write(f"\n===== {title} =====\n")
    with engine.connect() as conn:
        rows = conn.execute(text(
            "EXPLAIN (ANALYZE, BUFFERS) SELECT b.id FROM books b "
            "WHERE b.title ILIKE '%лес%' ORDER BY lower(b.title) LIMIT 20")).all()
        f.write("\n".join(r[0] for r in rows) + "\n")


def main() -> None:
    db_name = engine.url.database or ""
    if "bench" not in db_name:
        sys.exit(f"Отказ: база «{db_name}» не похожа на тестовую (в имени нет «bench») — скрипт очищает таблицы.")
    print(f"Заполнение: {N_BOOKS} книг, повторов: {REPEATS} …")
    seed()
    with engine.begin() as conn:
        for name in INDEXES:
            conn.execute(text(f"DROP INDEX IF EXISTS {name}"))
        conn.execute(text("ANALYZE"))
    before = run_phase("ДО: без индексов миграции 0002")

    with open("bench_explain.txt", "w", encoding="utf-8") as f:
        explain(f, "ДО индексов")
        with engine.begin() as conn:
            for sql in INDEXES.values():
                conn.execute(text(sql))
            conn.execute(text("ANALYZE"))
        after = run_phase("ПОСЛЕ: с индексами миграции 0002")
        explain(f, "ПОСЛЕ индексов")

    print("\n| Сценарий | До, медиана мс | После, медиана мс | Ускорение | До, p95 мс | После, p95 мс |")
    print("|---|---|---|---|---|---|")
    for name in SCENARIOS:
        (b50, b95), (a50, a95) = before[name], after[name]
        print(f"| {name} | {b50:.2f} | {a50:.2f} | ×{b50 / a50:.1f} | {b95:.2f} | {a95:.2f} |")
    print("\nПланы запросов сохранены в bench_explain.txt. Скопируйте таблицу в docs/upgrade/07-performance.md.")


if __name__ == "__main__":
    main()
