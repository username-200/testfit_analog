"""Application configuration, sourced entirely from environment variables.

No secrets or defaults with real-world consequences are hard-coded here;
see .env.example at the repository root for the full list of variables.
"""
from __future__ import annotations

import os
from functools import lru_cache


class Settings:
    # --- Database -----------------------------------------------------
    # SQLite by default for local/prototype use. Point DATABASE_URL at a
    # PostgreSQL DSN (e.g. postgresql+psycopg2://user:pass@host/db) for a
    # real online deployment.
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")

    # --- Auth -----------------------------------------------------------
    # JWT_SECRET_KEY has no safe default: the app refuses to start with a
    # weak/placeholder value outside explicit debug mode.
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # --- App ---------------------------------------------------------
    debug: bool = os.getenv("DEBUG", "false").lower() in ("1", "true", "yes")
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:8080").split(",")
        if origin.strip()
    ]

    # --- File storage --------------------------------------------------
    storage_dir: str = os.getenv("STORAGE_DIR", "./data/storage")
    max_upload_size_bytes: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024)))

    def validate(self) -> None:
        if not self.jwt_secret_key:
            if self.debug:
                self.jwt_secret_key = "insecure-debug-key-do-not-use-in-production"
            else:
                raise RuntimeError(
                    "JWT_SECRET_KEY environment variable is required (set it in .env). "
                    "Refusing to start with an empty/default secret."
                )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate()
    return settings
