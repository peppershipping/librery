"""
Оценки (ТЗ 4.2, 8, 15.1, 17).

Правила: оценка создаётся только для книги из личной библиотеки текущего
пользователя и только при статусе «Прочитано»; критерии — целые 1..10;
total = среднее трёх критериев (округление до одного знака), пересчитывается
при создании и изменении. Изменения оценок попадают в rating_audit
(changed_by заполняется из app.current_user_id).

Маршруты «тонкие»: правила — в RatingService (ТЗ 23).
"""

from fastapi import APIRouter, Depends, Path, Query, Response

from .. import models
from ..deps import get_current_user, get_rating_service
from ..models import Rating
from ..openapi_docs import errors
from ..ratelimit import DefaultLimit
from ..schemas import Page, PublicRatingOut, RatingIn, RatingOut, RatingPatch
from ..services.ratings import RatingService

router = APIRouter(tags=["Оценки"], dependencies=[DefaultLimit], responses=errors(401, 404, 409, 422, 429))


def _out(rating: Rating, book_id: int) -> RatingOut:
    return RatingOut(
        book_id=book_id,
        plot=rating.plot,
        characters=rating.characters,
        style=rating.style,
        total=rating.total,
        updated_at=rating.updated_at,
    )


@router.get("/books/{book_id}/rating", response_model=RatingOut, summary="Моя оценка книги")
def get_my_rating(
    book_id: int = Path(ge=1),
    user: models.User = Depends(get_current_user),
    service: RatingService = Depends(get_rating_service),
):
    return _out(service.get_mine(user.id, book_id), book_id)


@router.post("/books/{book_id}/rating", response_model=RatingOut, status_code=201, summary="Создать (или заменить) мою оценку")
def put_rating(
    payload: RatingIn,
    response: Response,
    book_id: int = Path(ge=1),
    user: models.User = Depends(get_current_user),
    service: RatingService = Depends(get_rating_service),
):
    """201 — оценка создана, 200 — существующая оценка обновлена."""
    rating, created = service.upsert(user.id, book_id, payload.plot, payload.characters, payload.style)
    if not created:
        response.status_code = 200
    return _out(rating, book_id)


@router.patch("/books/{book_id}/rating", response_model=RatingOut, summary="Изменить критерии моей оценки")
def patch_rating(
    payload: RatingPatch,
    book_id: int = Path(ge=1),
    user: models.User = Depends(get_current_user),
    service: RatingService = Depends(get_rating_service),
):
    return _out(service.patch(user.id, book_id, payload.plot, payload.characters, payload.style), book_id)


@router.get("/books/{book_id}/ratings", response_model=Page[PublicRatingOut], summary="Все оценки книги")
def list_book_ratings(
    book_id: int = Path(ge=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: RatingService = Depends(get_rating_service),
):
    rows, total = service.list_for_book(book_id, limit, offset)
    items = [
        PublicRatingOut(
            username=username, plot=r.plot, characters=r.characters, style=r.style, total=r.total, updated_at=r.updated_at
        )
        for r, username in rows
    ]
    return {"items": items, "limit": limit, "offset": offset, "total": total}
