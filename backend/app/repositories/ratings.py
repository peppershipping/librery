"""Репозиторий оценок (таблица ratings)."""

from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import Book, Rating, User, UserBook


class RatingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def set_audit_user(self, user_id: int) -> None:
        """Передаёт id пользователя триггеру аудита (переменная действует до конца транзакции)."""
        self.db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": str(user_id)})

    def book_exists(self, book_id: int) -> bool:
        return self.db.get(Book, book_id) is not None

    def create(self, entry: UserBook, plot: int, characters: int, style: int, total: Decimal) -> Rating:
        entry.rating = Rating(plot=plot, characters=characters, style=style, total=total)
        return entry.rating

    def update(self, rating: Rating, plot: int, characters: int, style: int, total: Decimal) -> Rating:
        rating.plot, rating.characters, rating.style, rating.total = plot, characters, style, total
        return rating

    def save(self, rating_owner: UserBook) -> bool:
        """False — нарушено UNIQUE (user_book_id): одновременное создание второй оценки."""
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            return False
        self.db.refresh(rating_owner.rating)  # total и updated_at посчитаны триггером БД
        return True

    def page_for_book(self, book_id: int, limit: int, offset: int) -> tuple[list[tuple[Rating, str]], int]:
        total = self.db.scalar(
            select(func.count(Rating.id)).join(UserBook, UserBook.id == Rating.user_book_id).where(UserBook.book_id == book_id)
        ) or 0
        rows = self.db.execute(
            select(Rating, User.username)
            .join(UserBook, UserBook.id == Rating.user_book_id)
            .join(User, User.id == UserBook.user_id)
            .where(UserBook.book_id == book_id)
            .order_by(Rating.updated_at.desc(), Rating.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return [(r, username) for r, username in rows], total
