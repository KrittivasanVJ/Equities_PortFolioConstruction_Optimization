"""FastAPI dependencies shared by the routers.

Endpoints declare what they need with the ``Annotated`` aliases at the bottom, for example
``def endpoint(user: CurrentUser, session: SessionDep)``. FastAPI resolves each dependency
once per request, so the endpoint and ``get_current_user`` share the same database session.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import session_scope
from .models import User
from .price_store import DatabasePriceStore
from .security import TokenError, decode_token
from .settings import Settings

_bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_session(request: Request) -> Iterator[Session]:
    """A database session for one request (committed when the request succeeds)."""
    yield from session_scope(request.app.state.session_factory)


def get_price_store(request: Request) -> DatabasePriceStore:
    return DatabasePriceStore(request.app.state.session_factory)


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
PriceStoreDep = Annotated[DatabasePriceStore, Depends(get_price_store)]
_BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


def get_current_user(credentials: _BearerDep, session: SessionDep, settings: SettingsDep) -> User:
    """The signed-in user. Every protected endpoint depends on this."""
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Please sign in.", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        claims = decode_token(credentials.credentials, settings.secret_key, "access")
    except TokenError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, str(exc), headers={"WWW-Authenticate": "Bearer"}
        ) from exc
    user = session.get(User, int(claims["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This account no longer exists.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
