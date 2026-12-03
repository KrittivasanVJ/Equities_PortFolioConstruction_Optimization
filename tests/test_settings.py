"""Configuration: safe defaults locally, and no weak signing key in production."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from portfolio_api.security import create_access_token, decode_token
from portfolio_api.settings import Settings


def test_an_empty_secret_works_locally():
    """A copied .env.example leaves APP_SECRET_KEY empty: sign-in must still work locally."""
    settings = Settings(_env_file=None, secret_key="")
    token, _ = create_access_token(1, "analyst", settings.secret_key, 1)
    assert decode_token(token, settings.secret_key, "access")["sub"] == "1"


@pytest.mark.parametrize("secret", ["", "too-short"])
def test_production_refuses_an_empty_or_weak_secret(secret):
    with pytest.raises(ValidationError, match="APP_SECRET_KEY"):
        Settings(_env_file=None, environment="production", secret_key=secret)


def test_production_accepts_a_long_random_secret():
    settings = Settings(_env_file=None, environment="production", secret_key="x" * 48)
    assert settings.environment == "production"
