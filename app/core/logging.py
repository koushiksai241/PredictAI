import logging
import sys

from app.core.config import settings


def setup_logging() -> None:
    """Configure root application logging."""
    log_level_name = "DEBUG" if settings.DEBUG and settings.LOG_LEVEL == "INFO" else settings.LOG_LEVEL
    log_level = getattr(logging, log_level_name.upper(), logging.INFO)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    # Keep third-party SQL/HTTP logs at WARNING unless DB_ECHO is explicitly enabled.
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.DB_ECHO else logging.WARNING
    )
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)
