"""Application settings, loaded from environment variables (see .env.example)."""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "HackRadar API"
    ENVIRONMENT: str = "development"  # development | production | test
    DEBUG: bool = False

    # mysql+pymysql://user:pass@host:3306/hackradar?charset=utf8mb4
    DATABASE_URL: str = "sqlite:///./hackradar_dev.db"

    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

   

    CORS_ORIGINS: list[str] = ["http://localhost:5173", "https://hackradar-delta.vercel.app"]
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_DEFAULT : str = "200/day"

    ENABLE_SCHEDULER: bool = False
    STATUS_REFRESH_MINUTES: int = 15
    INGESTION_INTERVAL_HOURS: int = 6
    CLOSING_SOON_DAYS: int = 3

    # Live scraper (app/scraper.py): Devfolio, Unstop, Devpost.
    # Runs once on startup, then every SCRAPE_INTERVAL_HOURS. Set ENABLE_SCRAPER=false to turn off.
    ENABLE_SCRAPER: bool = True
    SCRAPE_INTERVAL_HOURS: int = 6

    # Kaggle official API (https://github.com/Kaggle/kaggle-api). Optional.
    KAGGLE_USERNAME: str | None = None
    KAGGLE_KEY: str | None = None

    # Email notifications (optional; in-app notifications always work)
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None

    # AI features are disabled unless explicitly configured. No paid calls by default.
    AI_PROVIDER: str | None = None  # e.g. "anthropic"
    AI_API_KEY: str | None = None

    # Bootstrap admin created on startup if it does not exist
    INITIAL_ADMIN_EMAIL: str | None = None
    INITIAL_ADMIN_PASSWORD: str | None = None

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def split_origins(cls, v):
        if isinstance(v, str) and not v.startswith("["):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.JWT_SECRET_KEY == "change-me-in-production":
        raise RuntimeError("JWT_SECRET_KEY must be set in production")
    return s


settings = get_settings()
