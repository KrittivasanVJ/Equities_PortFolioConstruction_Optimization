"""Configuration, read from environment variables (or a ``.env`` file) prefixed ``APP_``.

Example ``.env`` for local development:

    APP_DATABASE_URL=postgresql+psycopg://localhost/equities_portfolio
    APP_SECRET_KEY=change-me
    APP_CORS_ORIGINS=["http://localhost:5173"]
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEVELOPMENT_SECRET = "development-only-secret-change-me"


class Settings(BaseSettings):
    """All settings of the web service."""

    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    environment: Literal["development", "production"] = "development"

    # Storage. SQLite needs no setup and is used by the tests; deployments use Postgres.
    database_url: str = "sqlite:///data/app.db"

    # Signing key for login sessions and reviewer links. Must be set in production.
    secret_key: str = _DEVELOPMENT_SECRET
    access_token_hours: int = 12
    review_link_days: int = 30

    # Browser origins allowed to call the API (the React app).
    cors_origins: list[str] = ["http://localhost:5173"]
    # Public address of the React app, used to build reviewer links.
    frontend_url: str = "http://localhost:5173"

    # Request limits that keep every analysis fast.
    max_tickers: int = 30

    @field_validator("secret_key", mode="before")
    @classmethod
    def _empty_secret_means_development_key(cls, value: object) -> object:
        # A freshly copied .env.example has "APP_SECRET_KEY=" with no value. Locally that means
        # the built-in development key; production refuses that key (next check).
        return value or _DEVELOPMENT_SECRET

    @model_validator(mode="after")
    def _require_real_secret_in_production(self) -> Settings:
        if self.environment == "production" and (
            self.secret_key == _DEVELOPMENT_SECRET or len(self.secret_key.encode()) < 32
        ):
            raise ValueError(
                "APP_SECRET_KEY must be a random value of at least 32 bytes in production "
                "(for example: python -c 'import secrets; print(secrets.token_urlsafe(48))')."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """The settings, read once per process."""
    return Settings()
