"""Зависимости FastAPI: текущий пользователь, необязательный пользователь, проверка роли admin."""

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from . import models
from .database import get_db
from .repositories.admin import AdminRepository
from .repositories.library import LibraryRepository
from .repositories.ratings import RatingRepository
from .security import decode_access_token
from .services.admin import AdminService
from .services.library import LibraryService
from .services.ratings import RatingService

# auto_error=False: ошибку 401 формируем сами в едином формате {"detail": ...}
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


def _user_from_token(token: str | None, db: Session) -> models.User | None:
    if not token:
        return None
    payload = decode_access_token(token)
    if payload is None:
        return None
    # user_id берём только из проверенного токена, а роль — из БД (не из токена):
    # так понижение роли действует сразу, не дожидаясь истечения access JWT.
    return db.get(models.User, int(payload["sub"]))


def get_current_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
    user = _user_from_token(token, db)
    if user is None:
        raise HTTPException(
            status_code=401, detail="Требуется авторизация", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


def get_optional_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User | None:
    """Для публичных маршрутов (каталог): с токеном добавляем данные пользователя."""
    return _user_from_token(token, db)


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    if user.role != models.ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Требуются права администратора")
    return user


# --- Dependency Injection (ТЗ 23): сервисы и репозитории передаются в маршруты через Depends,
# поэтому в тестах их можно подменить через app.dependency_overrides.
def get_library_repository(db: Session = Depends(get_db)) -> LibraryRepository:
    return LibraryRepository(db)


def get_rating_repository(db: Session = Depends(get_db)) -> RatingRepository:
    return RatingRepository(db)


def get_library_service(repo: LibraryRepository = Depends(get_library_repository)) -> LibraryService:
    return LibraryService(repo)


def get_rating_service(
    library_repo: LibraryRepository = Depends(get_library_repository),
    rating_repo: RatingRepository = Depends(get_rating_repository),
) -> RatingService:
    return RatingService(library_repo, rating_repo)


def get_admin_service(db: Session = Depends(get_db)) -> AdminService:
    return AdminService(AdminRepository(db))
