from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT and load the active User from PostgreSQL."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication credentials were not provided.")

    payload = decode_access_token(credentials.credentials)
    raw_sub = payload.get("sub")
    try:
        user_id = int(str(raw_sub))
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid authentication token subject.") from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Authenticated user no longer exists.")
    if not user.is_active:
        raise UnauthorizedError("User account is inactive.")

    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Build a dependency enforcing that the DB-loaded user holds an allowed role."""
    allowed = frozenset(allowed_roles)

    def _role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise ForbiddenError("You do not have permission to access this resource.")
        return current_user

    return _role_dependency
