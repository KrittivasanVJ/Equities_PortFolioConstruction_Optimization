"""Service health and the reference data the interface needs before the first analysis."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text

import portfolio_lib as pl

from ..dependencies import SessionDep, SettingsDep, get_current_user
from ..schemas import FactorModelOut, FactorOut, LimitsOut, MetaOut

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(session: SessionDep) -> dict[str, str]:
    """Liveness check for the load balancer and deployment scripts (no sign-in needed)."""
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/meta", response_model=MetaOut, dependencies=[Depends(get_current_user)])
def meta(settings: SettingsDep) -> MetaOut:
    """Defaults, factor models and limits, so the interface never hard-codes them."""
    models = []
    for model_id, factor_names in pl.FACTOR_MODELS.items():
        table = pl.load_factors(model_id)
        factors = [FactorOut(id=f, description=pl.FACTOR_DESCRIPTIONS[f]) for f in factor_names]
        models.append(
            FactorModelOut(
                id=model_id,
                name=pl.FACTOR_MODEL_NAMES[model_id],
                factors=factors,
                data_start=table.index.min().date(),
                data_end=table.index.max().date(),
            )
        )
    return MetaOut(
        default_tickers=pl.DEFAULT_TICKERS,
        default_start=pl.DEFAULT_START,
        default_end=pl.DEFAULT_END,
        default_risk_aversion=pl.DEFAULT_RISK_AVERSION,
        default_factor_model=pl.DEFAULT_FACTOR_MODEL,
        factor_models=models,
        limits=LimitsOut(
            min_tickers=pl.MIN_TICKERS,
            max_tickers=settings.max_tickers,
            min_trading_days=pl.MIN_TRADING_DAYS,
        ),
        trading_days_per_year=pl.TRADING_DAYS,
        var_confidence=pl.VAR_CONFIDENCE,
    )
