"""Running an analysis, and the history of past runs."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from ..analysis import run_analysis
from ..audit import record_event
from ..dependencies import CurrentUser, PriceStoreDep, SessionDep, SettingsDep
from ..models import AnalysisRun
from ..schemas import AnalysisOut, AnalysisRequest, RunSummaryOut

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.post("", response_model=AnalysisOut)
def analyse(
    body: AnalysisRequest,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    store: PriceStoreDep,
    settings: SettingsDep,
) -> AnalysisOut:
    """Build all three portfolios for the chosen stocks and period."""
    if len(body.tickers) > settings.max_tickers:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Choose at most {settings.max_tickers} stocks."
        )
    result = run_analysis(body, store, request.app.state.price_source)

    run = AnalysisRun(
        user_id=user.id,
        tickers=result.sample.tickers,
        start=result.sample.start,
        end=result.sample.end,
        factor_model=body.factor_model,
        days=result.sample.days,
        summary={
            "gmvp_volatility": result.gmvp.metrics.volatility,
            "gmvp_expected_return": result.gmvp.metrics.expected_return,
        },
    )
    session.add(run)
    session.flush()  # assigns run.id
    record_event(
        session, "analysis_run", user, {"run_id": run.id, "tickers": result.sample.tickers}, request
    )
    return result.model_copy(update={"run_id": run.id})


@router.get("/runs", response_model=list[RunSummaryOut])
def recent_runs(user: CurrentUser, session: SessionDep) -> list[AnalysisRun]:
    """The signed-in user's 20 most recent analyses."""
    query = (
        select(AnalysisRun)
        .where(AnalysisRun.user_id == user.id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(20)
    )
    return list(session.scalars(query))
