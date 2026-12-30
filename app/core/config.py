from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    APP_NAME: str = "PredictAI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str | None = None
    POSTGRES_USER: str | None = None
    POSTGRES_PASSWORD: str | None = None
    POSTGRES_HOST: str | None = None
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str | None = None

    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_PRE_PING: bool = True

    MAX_UPLOAD_FILE_SIZE_MB: int = 10

    MODEL_ARTIFACTS_DIR: Path = BASE_DIR / "ml_training" / "artifacts"
    MODEL_RANDOM_STATE: int = 42
    MODEL_TEST_SIZE: float = 0.2

    CHURN_PREDICTION_THRESHOLD: float = 0.50
    RISK_LOW_MAX_THRESHOLD: float = 0.35
    RISK_HIGH_MIN_THRESHOLD: float = 0.70
    MAX_BATCH_PREDICTION_SIZE: int = 500
    SHAP_TOP_N_FEATURES: int = 5

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: Annotated[int, Field(ge=1)] = 30

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        """Ensure JWT_SECRET_KEY is non-blank and at least 32 characters."""
        cleaned = value.strip()
        if not cleaned or len(cleaned) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be a non-blank secret of at least 32 characters."
            )
        return cleaned

    @model_validator(mode="after")
    def build_database_url(self) -> "Settings":
        """Build a URL-encoded DATABASE_URL from POSTGRES_* parts when not directly set."""
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self

        if (
            self.POSTGRES_USER
            and self.POSTGRES_PASSWORD is not None
            and self.POSTGRES_HOST
            and self.POSTGRES_DB
        ):
            self.DATABASE_URL = URL.create(
                drivername="postgresql+psycopg",
                username=self.POSTGRES_USER,
                password=self.POSTGRES_PASSWORD,
                host=self.POSTGRES_HOST,
                port=self.POSTGRES_PORT,
                database=self.POSTGRES_DB,
            ).render_as_string(hide_password=False)
            return self

        raise ValueError(
            "DATABASE_URL or POSTGRES_USER/POSTGRES_PASSWORD/POSTGRES_HOST/POSTGRES_DB must be configured."
        )

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.MAX_UPLOAD_FILE_SIZE_MB * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

