"""Репозиторий администрирования: статистика, пользователи, использование книг."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import FEEDBACK_HELPFUL, FEEDBACK_NOT_HELPFUL, Book, Rating, Recommendation, User, UserBook
from ..services.books import like_pattern


class AdminRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- статистика --------------------------------------------------------
    def stats(self) -> dict:
        count = lambda col: self.db.scalar(select(func.count(col))) or 0  # noqa: E731
        by_kind = dict(self.db.execute(select(Book.kind, func.count(Book.id)).group_by(Book.kind)).all())
        avg = self.db.scalar(select(func.avg(Rating.total)))
        feedback = dict(
            self.db.execute(
                select(Recommendation.feedback, func.count(Recommendation.id))
                .where(Recommendation.feedback.is_not(None))
                .group_by(Recommendation.feedback)
            ).all()
        )
        week_ago = datetime.now(UTC) - timedelta(days=7)
        return {
            "users_total": count(User.id),
            "admins_total": self.db.scalar(select(func.count(User.id)).where(User.role == "admin")) or 0,
            "new_users_7d": self.db.scalar(select(func.count(User.id)).where(User.created_at >= week_ago)) or 0,
            "books_total": count(Book.id),
            "books_by_kind": {k: by_kind.get(k, 0) for k in ("fiction", "scientific", "applied")},
            "library_entries": count(UserBook.id),
            "ratings_total": count(Rating.id),
            "avg_rating": round(float(avg), 1) if avg is not None else None,
            "feedback_helpful": feedback.get(FEEDBACK_HELPFUL, 0),
            "feedback_not_helpful": feedback.get(FEEDBACK_NOT_HELPFUL, 0),
        }

    # --- пользователи ------------------------------------------------------
    def list_users(
        self, q: str | None, role: str | None, limit: int, offset: int, user_id: int | None = None
    ) -> tuple[list[dict], int]:
        filters = []
        if user_id is not None:
            filters.append(User.id == user_id)
        if q:
            pattern = like_pattern(q)
            filters.append(or_(User.username.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")))
        if role:
            filters.append(User.role == role)
        total = self.db.scalar(select(func.count(User.id)).where(*filters)) or 0
        library_count = (
            select(func.count(UserBook.id)).where(UserBook.user_id == User.id).correlate(User).scalar_subquery()
        )
        ratings_count = (
            select(func.count(Rating.id))
            .join(UserBook, UserBook.id == Rating.user_book_id)
            .where(UserBook.user_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        rows = self.db.execute(
            select(User, library_count.label("library_count"), ratings_count.label("ratings_count"))
            .where(*filters)
            .order_by(User.created_at.desc(), User.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        items = [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": u.role,
                "created_at": u.created_at,
                "library_count": lib,
                "ratings_count": rat,
            }
            for u, lib, rat in rows
        ]
        return items, total

    def get_user(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def set_role(self, user: User, role: str) -> User:
        user.role = role
        self.db.commit()
        self.db.refresh(user)
        return user

    # --- книги -------------------------------------------------------------
    def get_book(self, book_id: int) -> Book | None:
        return self.db.get(Book, book_id)

    def book_readers(self, book_id: int) -> list[int]:
        return list(self.db.scalars(select(UserBook.user_id).where(UserBook.book_id == book_id)))

    def book_ratings_count(self, book_id: int) -> int:
        return (
            self.db.scalar(
                select(func.count(Rating.id)).join(UserBook, UserBook.id == Rating.user_book_id).where(UserBook.book_id == book_id)
            )
            or 0
        )

    def delete_book(self, book: Book) -> None:
        # записи библиотек и оценки удаляются каскадом (ON DELETE CASCADE)
        self.db.delete(book)
        self.db.commit()
