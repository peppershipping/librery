"""Описание ошибок в OpenAPI (ТЗ №19, п. 4.3): коды ответов видны в Swagger для каждого раздела."""

from pydantic import BaseModel


class ErrorOut(BaseModel):
    detail: str


class ValidationErrorItem(BaseModel):
    field: str
    message: str


class ValidationErrorOut(BaseModel):
    detail: str
    errors: list[ValidationErrorItem]


_DESCRIPTIONS = {
    401: "Нет, просрочен или недействителен токен; неверный логин или пароль",
    403: "Недостаточно прав (нужна роль admin)",
    404: "Ресурс не найден или принадлежит другому пользователю",
    409: "Конфликт: дубликат либо нарушено бизнес-правило (например, оценка непрочитанной книги)",
    422: "Ошибка валидации входных данных (поля и причины — в errors)",
    429: "Превышен лимит запросов или временная блокировка входа (заголовок Retry-After)",
}


def errors(*codes: int) -> dict:
    """responses={...} для APIRouter / декоратора маршрута."""
    return {
        code: {"model": ValidationErrorOut if code == 422 else ErrorOut, "description": _DESCRIPTIONS[code]}
        for code in codes
    }
