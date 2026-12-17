"""
Бизнес-логика оценок (ТЗ 4.2, 15.1 правила 27–31, 38; паттерн Service Layer, ТЗ 23).

Сервис знает правила (оценка — только для книги из библиотеки пользователя и
только при статусе «Прочитано», итог = среднее), но не знает про HTTP и SQL:
доступ к данным — через RatingRepository/LibraryRepository, ошибки — DomainError.
"""

from decimal import ROUND_HALF_UP, Decimal

from ..models import Rating, ReadingStatus, UserBook
from ..repositories.library import LibraryRepository
from ..repositories.ratings import RatingRepository
from . import recommender
from .domain import BookNotFound, NotInLibrary, RatingConflict, RatingNotAllowed, RatingNotFound


def compute_total(plot: int, characters: int, style: int) -> Decimal:
    """
    Итоговая оценка = (Сюжет + Персонажи + Стиль) / 3, округление до одного знака.
    Округление «half up» совпадает с ROUND() для NUMERIC в PostgreSQL, которым
    пользуется триггер recalc_rating_total.
    """
    return (Decimal(plot + characters + style) / Decimal(3)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


class RatingService:
    def __init__(self, library_repo: LibraryRepository, rating_repo: RatingRepository) -> None:
        self.library_repo = library_repo
        self.rating_repo = rating_repo

    # --- вспомогательное ---------------------------------------------------
    def _entry(self, user_id: int, book_id: int) -> UserBook:
        entry = self.library_repo.get_by_user_and_book(user_id, book_id)
        if entry is None:
            raise NotInLibrary()
        return entry

    @staticmethod
    def _require_read(entry: UserBook) -> None:
        if entry.status != ReadingStatus.read:
            raise RatingNotAllowed()

    def _save(self, user_id: int, entry: UserBook) -> Rating:
        if not self.rating_repo.save(entry):
            raise RatingConflict()
        recommender.invalidate(user_id)
        return entry.rating

    # --- сценарии ----------------------------------------------------------
    def get_mine(self, user_id: int, book_id: int) -> Rating:
        entry = self._entry(user_id, book_id)
        if entry.rating is None:
            raise RatingNotFound()
        return entry.rating

    def upsert(self, user_id: int, book_id: int, plot: int, characters: int, style: int) -> tuple[Rating, bool]:
        """Создаёт или заменяет оценку. Возвращает (оценка, создана_ли_впервые)."""
        entry = self._entry(user_id, book_id)
        self._require_read(entry)
        self.rating_repo.set_audit_user(user_id)
        total = compute_total(plot, characters, style)
        created = entry.rating is None
        if created:
            self.rating_repo.create(entry, plot, characters, style, total)
        else:
            self.rating_repo.update(entry.rating, plot, characters, style, total)
        return self._save(user_id, entry), created

    def patch(self, user_id: int, book_id: int, plot: int | None, characters: int | None, style: int | None) -> Rating:
        entry = self._entry(user_id, book_id)
        self._require_read(entry)
        rating = entry.rating
        if rating is None:
            raise RatingNotFound("Оценка ещё не создана — используйте POST")
        self.rating_repo.set_audit_user(user_id)
        new = (
            plot if plot is not None else rating.plot,
            characters if characters is not None else rating.characters,
            style if style is not None else rating.style,
        )
        self.rating_repo.update(rating, *new, compute_total(*new))
        return self._save(user_id, entry)

    def list_for_book(self, book_id: int, limit: int, offset: int):
        if not self.rating_repo.book_exists(book_id):
            raise BookNotFound("Книга не найдена")
        return self.rating_repo.page_for_book(book_id, limit, offset)
