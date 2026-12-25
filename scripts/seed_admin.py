"""Seed an initial admin user using environment-provided credentials.

Usage:
    $env:ADMIN_EMAIL="admin@predictai.com"
    $env:ADMIN_FULL_NAME="System Admin"
    $env:ADMIN_PASSWORD="StrongAdminPassword123!"
    python -m scripts.seed_admin
"""

import os
import sys

from app.core.logging import get_logger, setup_logging
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User
from app.repositories.user_repository import UserRepository

logger = get_logger(__name__)


def seed_admin_from_env() -> int:
    """Create an admin account from ADMIN_EMAIL, ADMIN_FULL_NAME, ADMIN_PASSWORD."""
    setup_logging()

    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    full_name = os.environ.get("ADMIN_FULL_NAME", "System Administrator").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")

    if not email or "@" not in email:
        logger.error("ADMIN_EMAIL environment variable is required and must be valid.")
        return 1
    if len(password) < 8:
        logger.error("ADMIN_PASSWORD environment variable must be at least 8 characters.")
        return 1

    db = SessionLocal()
    try:
        repo = UserRepository(db)
        existing = repo.get_by_email(email)
        if existing is not None:
            logger.info("Admin seed skipped: user already exists (id=%s).", existing.id)
            return 0

        admin = User(
            email=email,
            full_name=full_name or "System Administrator",
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )
        repo.create(admin)
        db.commit()
        logger.info("Created admin user id=%s.", admin.id)
        return 0
    except Exception as exc:
        db.rollback()
        logger.error("Failed to seed admin user: %s", type(exc).__name__)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(seed_admin_from_env())
