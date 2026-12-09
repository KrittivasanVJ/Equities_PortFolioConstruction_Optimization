"""The source code behind each step of the analysis, for the interface's code windows."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..dependencies import get_current_user
from ..schemas import CodeOut
from ..source_code import TOPICS, code_for

router = APIRouter(prefix="/api/source", tags=["source"], dependencies=[Depends(get_current_user)])


@router.get("/{topic}", response_model=CodeOut)
def source(topic: str) -> CodeOut:
    """The functions that compute one step, exactly as they run on this server."""
    if topic not in TOPICS:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Unknown topic {topic!r}; use one of {sorted(TOPICS)}."
        )
    return code_for(topic)
