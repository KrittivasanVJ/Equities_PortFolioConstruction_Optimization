"""The audit trail: a durable record of sign-ins, reviewer links and analyses.

The Principles lecture lists audit trails and access control under "Governance, Compliance &
Controls"; this module is that layer of the platform.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditEvent, User


def record_event(
    session: Session,
    action: str,
    user: User | None = None,
    detail: dict[str, Any] | None = None,
    request: Request | None = None,
) -> None:
    """Add an audit event to the current transaction.

    Args:
        session: the request's database session (committed with the request).
        action: what happened, e.g. ``"sign_in"``, ``"sign_in_failed"``, ``"analysis_run"``.
        user: who did it, if known.
        detail: small JSON-serialisable context (never passwords or tokens).
        request: the HTTP request, for the client's IP address.
    """
    ip_address = request.client.host if request is not None and request.client else None
    session.add(
        AuditEvent(
            user_id=user.id if user else None,
            action=action,
            detail=detail or {},
            ip_address=ip_address,
        )
    )
