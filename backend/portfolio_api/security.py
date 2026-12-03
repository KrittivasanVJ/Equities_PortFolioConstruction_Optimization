"""Passwords and signed tokens.

* Passwords are stored only as bcrypt hashes.
* Signed tokens (JWT, HS256, signed with ``APP_SECRET_KEY``) come in two kinds:
    access   proves who is signed in; the browser sends it as ``Authorization: Bearer <token>``.
    review   the reviewer link for the professor and TA. Opening the link exchanges it for an
             access token with the ``reviewer`` role. It expires after ``review_link_days``, and
             changing the secret key revokes every outstanding link at once.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import bcrypt
import jwt

ALGORITHM = "HS256"
TokenKind = Literal["access", "review"]


class TokenError(Exception):
    """A token is missing, malformed, expired, or of the wrong kind."""


# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    """A salted bcrypt hash of ``password`` (bcrypt reads at most 72 bytes; schemas enforce it)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str | None) -> bool:
    """True if ``password`` matches the stored hash. Accounts without a password never match."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:  # malformed hash, or a password longer than bcrypt accepts
        return False


# --------------------------------------------------------------------------- #
# Tokens
# --------------------------------------------------------------------------- #
def _encode(claims: dict[str, Any], kind: TokenKind, lifetime: timedelta, secret: str) -> str:
    now = datetime.now(UTC)
    payload = {
        **claims,
        "type": kind,
        "iat": now,
        "exp": now + lifetime,
        "jti": secrets.token_urlsafe(8),
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def create_access_token(user_id: int, role: str, secret: str, hours: int) -> tuple[str, datetime]:
    """An access token for a signed-in user, and the moment it expires."""
    lifetime = timedelta(hours=hours)
    token = _encode({"sub": str(user_id), "role": role}, "access", lifetime, secret)
    return token, datetime.now(UTC) + lifetime


def create_review_token(name: str, email: str, secret: str, days: int) -> str:
    """A reviewer link token for ``name`` (e.g. the professor), valid for ``days`` days."""
    return _encode({"name": name, "email": email}, "review", timedelta(days=days), secret)


def decode_token(token: str, secret: str, kind: TokenKind) -> dict[str, Any]:
    """The claims of a valid token of the expected kind.

    Raises:
        TokenError: the token is invalid, expired, or of another kind.
    """
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("This link or session has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("This link or session is not valid.") from exc
    if claims.get("type") != kind:
        raise TokenError("This link or session is not valid.")
    return claims
