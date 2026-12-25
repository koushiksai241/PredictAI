from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Data-access layer for User persistence operations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        """Fetch a user by primary key ID."""
        stmt = select(User).where(User.id == user_id)
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> User | None:
        """Fetch a user by normalized email address."""
        stmt = select(User).where(User.email == email.strip().lower())
        return self.db.scalar(stmt)

    def create(self, user: User) -> User:
        """Persist a new User instance (flush-only)."""
        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)
        return user
