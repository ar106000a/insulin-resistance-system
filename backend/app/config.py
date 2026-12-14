"""
Configuration (SDD §11 Security Design).

All settings come from environment variables / backend/.env, validated by
pydantic-settings. In production the app refuses to start with the
development secrets, so a mis-configured deploy fails loudly instead of
running with a guessable JWT secret or AES key.
"""
from __future__ import annotations

import base64
import hashlib
from functools import cached_property
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

_DEV_JWT = "dev-only-change-me-9f2c1a7e4b8d3f6a5c0e9d2b7a4f1c8e"
_DEV_AES = "ZGV2LW9ubHktMzItYnl0ZS1rZXktY2hhbmdlLW1lISE="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    ENV: str = Field("development", pattern="^(development|test|production)$")

    # --- Data layer (SDD §9: PostgreSQL) ---
    DATABASE_URL: str = "sqlite:///./insulin_dev.db"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    AUTO_MIGRATE: bool = True          # run `alembic upgrade head` on startup
    BOOTSTRAP_ON_STARTUP: bool = True  # containers bootstrap once in the entrypoint instead

    # --- Security (SDD §11) ---
    JWT_SECRET: str = _DEV_JWT
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60              # SDD: short expiry (1h)
    REFRESH_EXPIRE_DAYS: int = 7              # SDD: token rotation
    AES_KEY: str = _DEV_AES                   # base64 32 bytes -> AES-256-GCM
    BCRYPT_ROUNDS: int = 12                   # SDD §9.1: cost factor >= 12
    MAX_LOGIN_ATTEMPTS: int = 5               # SDD UC-04
    LOCKOUT_MINUTES: int = 5
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20
    COOKIE_SECURE: bool = False               # True behind HTTPS
    FRONTEND_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- AI engine ---
    MODEL_DIR: Path = PROJECT_DIR / "ml" / "artifacts"
    PREDICTION_CACHE_TTL: int = 600           # SDD §11.1: 10-min cache

    # --- Async / cache (SDD §10: Celery + Redis) ---
    REDIS_URL: str = ""                       # empty -> in-process cache
    CELERY_BROKER_URL: str = ""               # empty -> tasks run inline
    ALERT_SWEEP_MINUTES: int = 60

    LOG_LEVEL: str = "INFO"

    @model_validator(mode="after")
    def _production_guard(self) -> "Settings":
        if self.ENV == "production":
            problems = []
            if self.JWT_SECRET == _DEV_JWT or len(self.JWT_SECRET) < 32:
                problems.append("JWT_SECRET must be a unique value of 32+ characters")
            if self.AES_KEY == _DEV_AES:
                problems.append("AES_KEY must be a unique base64-encoded 32-byte key")
            if self.DATABASE_URL.startswith("sqlite"):
                problems.append("DATABASE_URL must point to PostgreSQL in production")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        if not self.MODEL_DIR.is_absolute():
            self.MODEL_DIR = (BACKEND_DIR / self.MODEL_DIR).resolve()
        return self

    @cached_property
    def aes_key_bytes(self) -> bytes:
        try:
            key = base64.b64decode(self.AES_KEY, validate=True)
            if len(key) == 32:
                return key
        except Exception:
            pass
        if self.ENV == "production":
            raise ValueError("AES_KEY must decode to exactly 32 bytes")
        return hashlib.sha256(self.AES_KEY.encode()).digest()

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.FRONTEND_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


settings = Settings()
