"""
Панель администратора (ТЗ: роль admin). Все маршруты требуют роль admin; роль читается из БД на каждом
запросе, поэтому понижение действует сразу. Маршруты «тонкие»: правила — в AdminService.
"""

from fastapi import APIRouter, Depends, Path, Query, Response

from .. import models
from ..deps import get_admin_service, require_admin
from ..openapi_docs import errors
from ..ratelimit import DefaultLimit
from ..schemas import AdminStats, AdminUserOut, BookOut, BookUpdate, BookUsage, Page, RoleUpdate
from ..services.admin import AdminService

router = APIRouter(
    prefix="/admin",
    tags=["Администрирование"],
    dependencies=[DefaultLimit, Depends(require_admin)],
    responses=errors(401, 403, 404, 409, 422, 429),
)


@router.get("/stats", response_model=AdminStats, summary="Сводная статистика приложения")
def stats(service: AdminService = Depends(get_admin_service)):
    return service.stats()


@router.get("/users", response_model=Page[AdminUserOut], summary="Пользователи (поиск, фильтр по роли, пагинация)")
def list_users(
    q: str | None = Query(None, max_length=100, description="Часть имени или email"),
    role: str | None = Query(None, pattern="^(user|admin)$"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: AdminService = Depends(get_admin_service),
):
    items, total = service.list_users((q or "").strip() or None, role, limit, offset)
    return {"items": items, "limit": limit, "offset": offset, "total": total}


@router.patch("/users/{user_id}", response_model=AdminUserOut, summary="Изменить роль пользователя")
def change_role(
    payload: RoleUpdate,
    user_id: int = Path(ge=1),
    admin: models.User = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
):
    """Нельзя изменить собственную роль (409). Новая роль действует со следующего запроса пользователя."""
    return service.change_role(admin, user_id, payload.role)


@router.get("/books/{book_id}/usage", response_model=BookUsage, summary="Сколько данных читателей связано с книгой")
def book_usage(book_id: int = Path(ge=1), service: AdminService = Depends(get_admin_service)):
    return service.book_usage(book_id)


@router.patch("/books/{book_id}", response_model=BookOut, summary="Изменить книгу каталога")
def update_book(
    payload: BookUpdate, book_id: int = Path(ge=1), service: AdminService = Depends(get_admin_service)
):
    return BookOut.model_validate(service.update_book(book_id, payload))


@router.delete("/books/{book_id}", status_code=204, summary="Удалить книгу из каталога (вместе с записями библиотек и оценками)")
def delete_book(book_id: int = Path(ge=1), service: AdminService = Depends(get_admin_service)):
    service.delete_book(book_id)
    return Response(status_code=204)
