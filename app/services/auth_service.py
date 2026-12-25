from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)

logger = get_logger(__name__)


class AuthService:
    """Business logic for user registration, authentication, and JWT issuance."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = UserRepository(db)

    def register_user(self, payload: UserRegisterRequest) -> User:
        """Register a new user account, always assigning the 'analyst' role."""
        if self.repository.get_by_email(payload.email) is not None:
            raise ConflictError("A user with this email already exists.")

        user = User(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role="analyst",
            is_active=True,
        )

        try:
            created = self.repository.create(user)
            self.db.commit()
            self.db.refresh(created)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("A user with this email already exists.") from exc
        except Exception:
            self.db.rollback()
            raise

        logger.info("Registered user id=%s role=%s", created.id, created.role)
        return created

    def login_user(self, payload: UserLoginRequest) -> TokenResponse:
        """Authenticate user credentials and issue a signed JWT access token."""
        user = self.repository.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password.")

        if not user.is_active:
            raise UnauthorizedError("User account is inactive.")

        access_token, expires_in = create_access_token(
            subject=user.id,
            role=user.role,
        )
        logger.info("Authenticated user id=%s role=%s", user.id, user.role)

        return TokenResponse(
            access_token=access_token,
            expires_in=expires_in,
            user=UserResponse.model_validate(user),
        )
