"""Бизнес-логика личной библиотеки (ТЗ 4.1, 15.1 правила 26, 32, 38; Service Layer)."""

from ..models import ReadingStatus, UserBook
from ..repositories.library import LibraryRepository
from ..schemas import LibraryStats
from . import recommender
from .domain import BookNotFound, DuplicateEntry, EntryNotFound


class LibraryService:
    def __init__(self, repo: LibraryRepository) -> None:
        self.repo = repo

    def _own(self, user_id: int, entry_id: int) -> UserBook:
        entry = self.repo.get_for_user(user_id, entry_id)
        if entry is None:
            raise EntryNotFound()
        return entry

    def list(
        self, user_id: int, status: ReadingStatus | None, sort: str, order: str, limit: int, offset: int, kind: str | None = None
    ) -> dict:
        entries, total = self.repo.list_page(user_id, status, sort, order, limit, offset, kind)
        return {"items": entries, "limit": limit, "offset": offset, "total": total}

    def stats(self, user_id: int) -> LibraryStats:
        counts = self.repo.status_counts(user_id)
        ratings_count, avg = self.repo.ratings_summary(user_id)
        return LibraryStats(
            total=sum(counts.values()),
            want_to_read=counts.get(ReadingStatus.want_to_read, 0),
            in_progress=counts.get(ReadingStatus.in_progress, 0),
            read=counts.get(ReadingStatus.read, 0),
            ratings_count=ratings_count,
            avg_rating=round(avg, 1) if avg is not None else None,
        )

    def add(self, user_id: int, book_id: int, status: ReadingStatus) -> UserBook:
        if not self.repo.book_exists(book_id):
            raise BookNotFound()
        if self.repo.exists(user_id, book_id):
            raise DuplicateEntry()
        entry = self.repo.add(user_id, book_id, status)
        if entry is None:  # одновременное добавление: сработал UNIQUE (user_id, book_id)
            raise DuplicateEntry()
        recommender.invalidate(user_id)
        return self._own(user_id, entry.id)

    def change_status(self, user_id: int, entry_id: int, status: ReadingStatus) -> UserBook:
        entry = self._own(user_id, entry_id)
        entry.status = status
        self.repo.commit()
        recommender.invalidate(user_id)
        return entry

    def remove(self, user_id: int, entry_id: int) -> None:
        self.repo.delete(self._own(user_id, entry_id))
        recommender.invalidate(user_id)
