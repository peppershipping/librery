"""
Личная библиотека (ТЗ 4.1, 8, 17): список со статусами, добавление, смена
статуса, удаление. user_id всегда берётся из проверенного токена — чужие
записи недоступны (проверка владельца на сервере, ТЗ 14.3).

Маршруты «тонкие»: разбор HTTP и схемы ответа; правила — в LibraryService (ТЗ 23).
"""

from fastapi import APIRouter, Depends, Path, Query, Response

from .. import models
from ..deps import get_current_user, get_library_service
from ..models import ReadingStatus
from ..openapi_docs import errors
from ..ratelimit import DefaultLimit
from ..schemas import BookKind, LibraryCreate, LibraryItem, LibrarySort, LibraryStats, LibraryUpdate, Page, SortOrder
from ..services.library import LibraryService

router = APIRouter(prefix="/library", tags=["Личная библиотека"], dependencies=[DefaultLimit], responses=errors(401, 404, 409, 422, 429))


@router.get("", response_model=Page[LibraryItem], summary="Моя библиотека (фильтр по статусу, сортировка, пагинация)")
def list_library(
    status: ReadingStatus | None = Query(None, description="Фильтр по статусу чтения"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    kind: BookKind | None = Query(None, description="Фильтр по виду литературы"),
    sort: LibrarySort = Query("added"),
    order: SortOrder = Query("desc"),
    user: models.User = Depends(get_current_user),
    service: LibraryService = Depends(get_library_service),
):
    return service.list(user.id, status, sort, order, limit, offset, kind)


@router.get("/stats", response_model=LibraryStats, summary="Статистика библиотеки (для профиля)")
def library_stats(user: models.User = Depends(get_current_user), service: LibraryService = Depends(get_library_service)):
    return service.stats(user.id)


@router.post("", response_model=LibraryItem, status_code=201, summary="Добавить книгу в библиотеку")
def add_to_library(
    payload: LibraryCreate,
    user: models.User = Depends(get_current_user),
    service: LibraryService = Depends(get_library_service),
):
    return service.add(user.id, payload.book_id, payload.status)


@router.patch("/{entry_id}", response_model=LibraryItem, summary="Изменить статус чтения")
def update_status(
    payload: LibraryUpdate,
    entry_id: int = Path(ge=1),
    user: models.User = Depends(get_current_user),
    service: LibraryService = Depends(get_library_service),
):
    return service.change_status(user.id, entry_id, payload.status)


@router.delete("/{entry_id}", status_code=204, summary="Удалить книгу из библиотеки (из каталога не удаляется)")
def delete_entry(
    entry_id: int = Path(ge=1),
    user: models.User = Depends(get_current_user),
    service: LibraryService = Depends(get_library_service),
):
    service.remove(user.id, entry_id)
    return Response(status_code=204)
