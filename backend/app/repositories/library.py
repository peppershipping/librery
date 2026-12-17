"""Репозиторий личной библиотеки (таблица user_books)."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..models import Book, Rating, ReadingStatus, UserBook

ENTRY_OPTIONS = (
    selectinload(UserBook.book).selectinload(Book.authors),
    selectinload(UserBook.book).selectinload(Book.genres),
    selectinload(UserBook.rating),
)

SORT_COLUMNS = {
    "added": lambda: UserBook.added_at,
    "title": lambda: func.lower(Book.title),
    "status": lambda: UserBook.status,
    "rating": lambda: Rating.total,
}


class LibraryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def book_exists(self, book_id: int) -> bool:
        return self.db.get(Book, book_id) is not None

    def get_for_user(self, user_id: int, entry_id: int) -> UserBook | None:
        return self.db.scalar(
            select(UserBook).where(UserBook.id == entry_id, UserBook.user_id == user_id).options(*ENTRY_OPTIONS)
        )

    def exists(self, user_id: int, book_id: int) -> bool:
        return self.db.scalar(select(UserBook.id).where(UserBook.user_id == user_id, UserBook.book_id == book_id)) is not None

    def get_by_user_and_book(self, user_id: int, book_id: int) -> UserBook | None:
        return self.db.scalar(
            select(UserBook)
            .where(UserBook.user_id == user_id, UserBook.book_id == book_id)
            .options(selectinload(UserBook.rating))
        )

    def add(self, user_id: int, book_id: int, status: ReadingStatus) -> UserBook | None:
        """None — нарушено UNIQUE (user_id, book_id): запись уже есть (гонка двух запросов)."""
        entry = UserBook(user_id=user_id, book_id=book_id, status=status)
        self.db.add(entry)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            return None
        return entry

    def list_page(
        self,
        user_id: int,
        status: ReadingStatus | None,
        sort: str,
        order: str,
        limit: int,
        offset: int,
        kind: str | None = None,
    ) -> tuple[list[UserBook], int]:
        filters = [UserBook.user_id == user_id]
        if status is not None:
            filters.append(UserBook.status == status)
        if kind:
            filters.append(Book.kind == kind)
        total = (
            self.db.scalar(select(func.count(UserBook.id)).join(Book, Book.id == UserBook.book_id).where(*filters)) or 0
        )
        column = SORT_COLUMNS[sort]()
        direction = column.desc() if order == "desc" else column.asc()
        if sort == "rating":
            direction = direction.nulls_last()
        entries = self.db.scalars(
            select(UserBook)
            .join(Book, Book.id == UserBook.book_id)
            .outerjoin(Rating, Rating.user_book_id == UserBook.id)
            .where(*filters)
            .options(*ENTRY_OPTIONS)
            .order_by(direction, UserBook.id)
            .limit(limit)
            .offset(offset)
        ).all()
        return list(entries), total

    def status_counts(self, user_id: int) -> dict:
        return {
            status: count
            for status, count in self.db.execute(
                select(UserBook.status, func.count(UserBook.id)).where(UserBook.user_id == user_id).group_by(UserBook.status)
            ).all()
        }

    def ratings_summary(self, user_id: int) -> tuple[int, float | None]:
        count, avg = self.db.execute(
            select(func.count(Rating.id), func.avg(Rating.total))
            .join(UserBook, UserBook.id == Rating.user_book_id)
            .where(UserBook.user_id == user_id)
        ).one()
        return int(count), (float(avg) if avg is not None else None)

    def delete(self, entry: UserBook) -> None:
        self.db.delete(entry)  # оценка удаляется каскадно, книга каталога остаётся
        self.db.commit()

    def commit(self) -> None:
        self.db.commit()
