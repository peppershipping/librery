"""
Администрирование (Service Layer): правила для действий администратора.

* смена роли пользователя — нельзя менять собственную роль (иначе можно остаться без администраторов);
* изменение книги — название + авторы остаются уникальными, поисковый вектор и кэш каталога обновляются;
* удаление книги — каскадно удаляет записи библиотек и оценки, у затронутых читателей сбрасывается кэш рекомендаций.
Права admin проверяет зависимость require_admin в роутере; роль читается из БД на каждом запросе.
"""

from .. import cache
from ..models import Book, User
from ..repositories.admin import AdminRepository
from ..schemas import BookUpdate
from . import books as books_service
from . import recommender
from .domain import BookAlreadyExists, BookNotFound, CannotChangeOwnRole, UserNotFound


class AdminService:
    def __init__(self, repo: AdminRepository) -> None:
        self.repo = repo

    def stats(self) -> dict:
        return self.repo.stats()

    def list_users(self, q: str | None, role: str | None, limit: int, offset: int):
        return self.repo.list_users(q, role, limit, offset)

    def change_role(self, actor: User, user_id: int, role: str) -> dict:
        if actor.id == user_id:
            raise CannotChangeOwnRole()
        user = self.repo.get_user(user_id)
        if user is None:
            raise UserNotFound()
        self.repo.set_role(user, role)
        items, _ = self.repo.list_users(None, None, 1, 0, user_id=user_id)
        return items[0]

    def _book(self, book_id: int) -> Book:
        book = self.repo.get_book(book_id)
        if book is None:
            raise BookNotFound("Книга не найдена")
        return book

    def book_usage(self, book_id: int) -> dict:
        self._book(book_id)
        return {
            "library_entries": len(self.repo.book_readers(book_id)),
            "ratings": self.repo.book_ratings_count(book_id),
        }

    def update_book(self, book_id: int, payload: BookUpdate) -> Book:
        book = self._book(book_id)
        db = self.repo.db
        try:
            books_service.update_book(db, book, **payload.model_dump(exclude_unset=True))
            db.commit()
        except books_service.DuplicateBookError:
            db.rollback()
            raise BookAlreadyExists() from None
        cache.bump("catalog")
        db.refresh(book, attribute_names=["authors", "genres"])
        return book

    def delete_book(self, book_id: int) -> None:
        book = self._book(book_id)
        readers = self.repo.book_readers(book_id)
        self.repo.delete_book(book)
        cache.bump("catalog")
        for user_id in readers:  # профиль вкуса этих читателей изменился
            recommender.invalidate(user_id)
