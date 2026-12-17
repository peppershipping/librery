"""Модульные тесты Service Layer / Factory / Strategy (ТЗ 24.1): без БД и без сети."""

from types import SimpleNamespace

import pytest

from app.config import Settings
from app.integrations.llm_client import DisabledLLMClient, OpenAICompatibleClient, create_llm_client
from app.models import ReadingStatus
from app.services import llm
from app.services.domain import NotInLibrary, RatingNotAllowed, RatingNotFound
from app.services.ratings import RatingService
from app.services.recommender_engine import DEFAULT_STRATEGY, BookDoc, TfidfCosineStrategy


class FakeLibraryRepo:
    def __init__(self, entry=None):
        self.entry = entry

    def get_by_user_and_book(self, user_id, book_id):
        return self.entry


class FakeRatingRepo:
    def __init__(self, save_ok=True):
        self.save_ok, self.audit = save_ok, []

    def set_audit_user(self, user_id):
        self.audit.append(user_id)

    def create(self, entry, plot, characters, style, total):
        entry.rating = SimpleNamespace(plot=plot, characters=characters, style=style, total=total)
        return entry.rating

    def update(self, rating, plot, characters, style, total):
        rating.plot, rating.characters, rating.style, rating.total = plot, characters, style, total
        return rating

    def save(self, entry):
        return self.save_ok


def _entry(status, rating=None):
    return SimpleNamespace(status=status, rating=rating)


def test_rating_requires_book_in_library():
    service = RatingService(FakeLibraryRepo(None), FakeRatingRepo())
    with pytest.raises(NotInLibrary):
        service.upsert(1, 10, 8, 9, 7)


@pytest.mark.parametrize("status", [ReadingStatus.want_to_read, ReadingStatus.in_progress])
def test_rating_forbidden_until_read(status):
    service = RatingService(FakeLibraryRepo(_entry(status)), FakeRatingRepo())
    with pytest.raises(RatingNotAllowed):
        service.upsert(1, 10, 8, 9, 7)


def test_rating_created_with_total_and_audit_user():
    repo = FakeRatingRepo()
    service = RatingService(FakeLibraryRepo(_entry(ReadingStatus.read)), repo)
    rating, created = service.upsert(5, 10, 9, 9, 8)
    assert created is True
    assert float(rating.total) == 8.7  # 26 / 3
    assert repo.audit == [5]


def test_patch_recalculates_total_from_merged_criteria():
    existing = SimpleNamespace(plot=8, characters=9, style=7, total=8.0)
    service = RatingService(FakeLibraryRepo(_entry(ReadingStatus.read, existing)), FakeRatingRepo())
    rating = service.patch(1, 10, plot=10, characters=None, style=None)
    assert (rating.plot, rating.characters, rating.style) == (10, 9, 7)
    assert float(rating.total) == 8.7


def test_patch_without_rating_is_404():
    service = RatingService(FakeLibraryRepo(_entry(ReadingStatus.read)), FakeRatingRepo())
    with pytest.raises(RatingNotFound):
        service.patch(1, 10, 5, None, None)


def test_llm_factory_selects_implementation_by_settings():
    assert isinstance(create_llm_client(Settings(openai_api_key=None)), DisabledLLMClient)
    assert isinstance(create_llm_client(Settings(openai_api_key="k")), OpenAICompatibleClient)


def test_llm_failure_returns_none_so_recommendations_continue():
    class Broken:
        enabled = True

        def complete(self, system, user, max_tokens=700):
            return None

    items = [{"book_id": 1, "title": "A", "authors": [], "genres": []}]
    assert llm.explain(["B"], items, client=Broken()) is None
    assert llm.explain(["B"], items, client=DisabledLLMClient()) is None


def test_llm_explain_accepts_only_known_book_ids():
    class Fake:
        enabled = True

        def complete(self, system, user, max_tokens=700):
            return '{"1": "Подойдёт", "99": "чужая книга"}'

    items = [{"book_id": 1, "title": "A", "authors": [], "genres": []}]
    assert llm.explain([], items, client=Fake()) == {1: "Подойдёт"}


def test_default_ranking_strategy_is_tfidf_and_prefers_similar_book():
    assert isinstance(DEFAULT_STRATEGY, TfidfCosineStrategy)
    liked = BookDoc(1, "Космос", "полёт к звёздам и космические корабли", genres=["Фантастика"])
    similar = BookDoc(2, "Звёзды", "космические корабли и полёт", genres=["Фантастика"])
    other = BookDoc(3, "Борщ", "рецепты супов и кухня", genres=["Кулинария"])
    ranked = DEFAULT_STRATEGY.rank([similar, other], [(liked, 3.0)])
    assert ranked and ranked[0].book_id == 2
