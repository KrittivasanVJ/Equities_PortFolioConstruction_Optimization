"""Signing in: with a password (team members) or with a reviewer link (professor, TA)."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from ..audit import record_event
from ..dependencies import CurrentUser, SessionDep, SettingsDep
from ..models import User
from ..schemas import ReviewLinkRequest, SessionOut, SignInRequest, UserOut
from ..security import (
    TokenError,
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from ..settings import Settings

router = APIRouter(prefix="/api/auth", tags=["authentication"])

# Checking a password against this hash when the email is unknown makes a failed sign-in take
# the same time either way, so response times do not reveal which emails have accounts.
_TIMING_DECOY_HASH = hash_password("timing-decoy")


def _open_session(user: User, settings: Settings) -> SessionOut:
    token, expires_at = create_access_token(
        user.id, user.role, settings.secret_key, settings.access_token_hours
    )
    user.last_sign_in_at = datetime.now(UTC)
    return SessionOut(access_token=token, expires_at=expires_at, user=UserOut.model_validate(user))


@router.post("/sign-in", response_model=SessionOut)
def sign_in(
    body: SignInRequest, request: Request, session: SessionDep, settings: SettingsDep
) -> SessionOut:
    """Sign in with a username (or email address) and password; case does not matter."""
    email = body.email.strip().lower()
    user = session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        if user is None:
            verify_password(body.password, _TIMING_DECOY_HASH)
        record_event(session, "sign_in_failed", None, {"email": email}, request)
        session.commit()  # keep the audit event even though the request fails
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Username or password is incorrect.")
    record_event(session, "sign_in", user, request=request)
    return _open_session(user, settings)


@router.post("/review", response_model=SessionOut)
def open_review_link(
    body: ReviewLinkRequest, request: Request, session: SessionDep, settings: SettingsDep
) -> SessionOut:
    """Exchange a reviewer link for a session with the ``reviewer`` role."""
    try:
        claims = decode_token(body.token, settings.secret_key, "review")
    except TokenError as exc:
        record_event(session, "review_link_rejected", None, {"reason": str(exc)}, request)
        session.commit()  # keep the audit event even though the request fails
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    name = str(claims.get("name") or "Reviewer")
    email = str(claims.get("email") or "").strip().lower()
    if not email:  # links without an email get a stable placeholder address per reviewer name
        email = f"{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}@reviewers.local"
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name=name, role="reviewer")
        session.add(user)
        session.flush()  # assigns user.id
    record_event(session, "review_link_used", user, request=request)
    return _open_session(user, settings)


@router.get("/me", response_model=UserOut)
def who_am_i(user: CurrentUser) -> UserOut:
    """The signed-in user (the interface calls this to restore a session)."""
    return UserOut.model_validate(user)
