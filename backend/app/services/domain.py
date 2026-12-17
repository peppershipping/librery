"""
Доменные исключения бизнес-слоя (ТЗ 23, Service Layer).

Сервисы не знают про HTTP: они бросают DomainError с кодом и текстом, а
обработчик в errors.py превращает его в ответ единого формата {"detail": ...}.
Так бизнес-правила тестируются без FastAPI.
"""


class DomainError(Exception):
    status_code = 400
    detail = "Ошибка запроса"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__(detail or self.detail)
        self.detail = detail or self.detail


class BookNotFound(DomainError):
    status_code = 404
    detail = "Книга не найдена в каталоге"


class EntryNotFound(DomainError):
    """Чужая и несуществующая запись неотличимы (404)."""

    status_code = 404
    detail = "Запись не найдена в вашей библиотеке"


class NotInLibrary(DomainError):
    status_code = 404
    detail = "Книга не найдена в вашей библиотеке"


class RatingNotFound(DomainError):
    status_code = 404
    detail = "Вы ещё не оценивали эту книгу"


class DuplicateEntry(DomainError):
    status_code = 409
    detail = "Эта книга уже есть в вашей библиотеке"


class RatingNotAllowed(DomainError):
    """Оценивать можно только книги со статусом «Прочитано» (правило 28)."""

    status_code = 409
    detail = "Оценивать можно только книги со статусом «Прочитано»"


class RatingConflict(DomainError):
    status_code = 409
    detail = "Оценка этой книги уже существует"


class UserNotFound(DomainError):
    status_code = 404
    detail = "Пользователь не найден"


class CannotChangeOwnRole(DomainError):
    """Админ не может изменить собственную роль — иначе можно случайно остаться без администраторов."""

    status_code = 409
    detail = "Нельзя изменить собственную роль"


class BookAlreadyExists(DomainError):
    status_code = 409
    detail = "Книга с таким названием и авторами уже есть в каталоге"
