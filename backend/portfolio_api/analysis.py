"""Run the engine for one request and assemble the explainable response.

Each portfolio is returned with the quantities that explain it (factor exposures, risk
contributions) and with checks that verify its defining property. The interface can then
show *why* the weights are what they are, and *that* they are correct.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import portfolio_lib as pl
from portfolio_lib import (
    DEFAULT_RISK_AVERSION,
    FACTOR_DESCRIPTIONS,
    FACTOR_MODEL_NAMES,
    TRADING_DAYS,
    PriceSource,
    PriceStore,
)

from .schemas import (
    AnalysisOut,
    AnalysisRequest,
    AssetOut,
    CheckOut,
    EstimatesOut,
    FactorsOut,
    GrowthOut,
    MeanVarianceOut,
    MeanVariancePointOut,
    MetricsOut,
    MinNormOut,
    NoticeOut,
    PortfolioOut,
    RiskReturnPoint,
    SampleOut,
)

MAX_CHART_POINTS = 500  # growth charts are thinned to about this many dates
RANDOM_PORTFOLIOS = 600  # random fully invested portfolios on the frontier chart
EXACT = 1e-9  # tolerance for properties that hold exactly in theory


# --------------------------------------------------------------------------- #
# Checks: each verifies the defining property of a portfolio
# --------------------------------------------------------------------------- #
def _budget_check(w: np.ndarray) -> CheckOut:
    total = float(w.sum())
    return CheckOut(
        label="Fully invested: the weights sum to 1",
        detail=f"sum of the weights = {total:.10f}",
        passed=abs(total - 1.0) < EXACT,
    )


def _gmvp_checks(w: np.ndarray, Sigma: np.ndarray, random_variances: np.ndarray) -> list[CheckOut]:
    marginal = Sigma @ w
    gap = float(np.ptp(marginal) / abs(marginal.mean()))
    variance = float(w @ Sigma @ w)
    lowest = float(random_variances.min())
    return [
        _budget_check(w),
        CheckOut(
            label="Every stock adds the same marginal risk",
            detail=f"largest relative difference {gap:.1e}",
            passed=gap < 1e-8,
        ),
        CheckOut(
            label=f"Lower risk than all {len(random_variances)} random portfolios",
            detail=f"the least risky one has {lowest / variance:.3f}× its variance",
            passed=lowest >= variance * (1 - 1e-12),
        ),
    ]


def _frontier_variance(family: pl.MeanVarianceFamily, mean: float) -> float:
    """Lowest variance of any fully invested portfolio with daily mean ``mean``:
    (C·m² − 2A·m + B) / D."""
    return (family.C * mean**2 - 2 * family.A * mean + family.B) / family.D


def _mean_variance_checks(
    w: np.ndarray, lam: float, family: pl.MeanVarianceFamily, mu: np.ndarray, Sigma: np.ndarray
) -> list[CheckOut]:
    deviation = float(np.abs(mu - lam * (Sigma @ w) - family.gamma(lam)).max())
    scale = float(np.abs(mu).max())
    mean, variance = float(w @ mu), float(w @ Sigma @ w)
    frontier = _frontier_variance(family, mean) if family.D > 0 else variance
    return [
        _budget_check(w),
        CheckOut(
            label="Optimal: μ − λΣw equals γ for every stock",
            detail=f"largest deviation {deviation:.1e}",
            passed=deviation <= 1e-8 * scale,
        ),
        CheckOut(
            label="It lies on the efficient frontier",
            detail=f"variance off the frontier by {abs(variance - frontier) / variance:.1e}",
            passed=abs(variance - frontier) <= 1e-8 * variance,
        ),
    ]


def _min_norm_checks(w: np.ndarray, B: np.ndarray, k: int, factor: str) -> list[CheckOut]:
    exposures = B.T @ w
    others = np.delete(exposures, k)
    largest_other = float(np.abs(others).max()) if others.size else 0.0
    target = np.eye(B.shape[1])[k]
    reference, *_ = np.linalg.lstsq(B.T, target, rcond=None)  # independent minimum-norm solver
    difference = float(np.abs(w - reference).max())
    return [
        CheckOut(
            label=f"Exposure to {factor} is exactly 1",
            detail=f"{factor} exposure = {exposures[k]:.10f}",
            passed=abs(exposures[k] - 1.0) < EXACT,
        ),
        CheckOut(
            label="Exposure to every other factor is 0",
            detail=f"largest other exposure {largest_other:.1e}",
            passed=largest_other < EXACT,
        ),
        CheckOut(
            label="Smallest such portfolio (least sum of squared weights)",
            detail=f"matches an independent solver to {difference:.1e}",
            passed=difference < EXACT,
        ),
    ]


# --------------------------------------------------------------------------- #
# Building blocks of the response
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class _Inputs:
    """The estimates every portfolio is evaluated against."""

    returns: pd.DataFrame
    mu: np.ndarray
    Sigma: np.ndarray
    B: np.ndarray
    rf_daily: float

    def metrics(self, w: np.ndarray) -> MetricsOut:
        m = pl.portfolio_metrics(w, self.returns, self.mu, self.Sigma, self.rf_daily)
        sharpe = m.sharpe_ratio if np.isfinite(m.sharpe_ratio) else None
        return MetricsOut(
            expected_return=m.expected_return,
            volatility=m.volatility,
            sharpe_ratio=sharpe,
            value_at_risk=m.value_at_risk,
            expected_shortfall=m.expected_shortfall,
            max_drawdown=m.max_drawdown,
            gross_leverage=m.gross_leverage,
            net_exposure=m.net_exposure,
            short_positions=m.short_positions,
            confidence=m.confidence,
        )

    def portfolio(self, w: np.ndarray, checks: list[CheckOut]) -> dict:
        """The fields shared by every portfolio in the response."""
        return {
            "weights": w.tolist(),
            "metrics": self.metrics(w),
            "exposures": (self.B.T @ w).tolist(),
            "risk_contributions": pl.risk_contributions(w, self.Sigma).tolist(),
            "checks": checks,
        }


def _thin(index: pd.DatetimeIndex, max_points: int = MAX_CHART_POINTS) -> np.ndarray:
    """Positions of at most ~``max_points`` evenly spaced dates, always keeping the last."""
    step = max(1, int(np.ceil(len(index) / max_points)))
    positions = np.arange(0, len(index), step)
    return positions if positions[-1] == len(index) - 1 else np.append(positions, len(index) - 1)


def _assets(returns: pd.DataFrame, mu: np.ndarray, Sigma: np.ndarray) -> list[AssetOut]:
    volatility = np.sqrt(np.diag(Sigma) * TRADING_DAYS)
    expected = mu * TRADING_DAYS
    return [
        AssetOut(
            ticker=t,
            expected_return=float(expected[i]),
            volatility=float(volatility[i]),
            return_per_risk=float(expected[i] / volatility[i]),
            max_drawdown=pl.max_drawdown(returns[t].to_numpy()),
        )
        for i, t in enumerate(returns.columns)
    ]


def _growth(sample: pl.ReturnsSample) -> GrowthOut:
    growth = sample.growth()
    keep = _thin(growth.index)
    thinned = growth.iloc[keep]
    return GrowthOut(
        dates=[d.date() for d in thinned.index],
        series={t: thinned[t].round(6).tolist() for t in thinned.columns},
    )


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def run_analysis(
    request: AnalysisRequest,
    store: PriceStore,
    source: PriceSource = pl.download_adjusted_close,
    today: pd.Timestamp | None = None,
) -> AnalysisOut:
    """Data → estimates → the three portfolios → explainable response.

    Raises:
        PortfolioInputError: the request cannot produce meaningful portfolios (the message
            says why and how to fix it).
    """
    # 1. Data: aligned daily simple returns.
    sample = pl.fetch_returns(request.tickers, request.start, request.end, store, source, today)
    returns = sample.returns

    # 2. Estimates: μ, Σ and the factor loadings B.
    mu, Sigma = pl.estimate_moments(returns)
    diagnostics = pl.covariance_diagnostics(Sigma)
    loadings, factor_notices = pl.estimate_factor_loadings(returns, request.factor_model)
    notices = [*sample.notices, *factor_notices]
    if diagnostics.notice is not None:
        notices.append(diagnostics.notice)
    inputs = _Inputs(returns, mu, Sigma, loadings.B, loadings.rf_daily)

    # 3. The three portfolios.
    random_means, random_variances = pl.random_portfolios(mu, Sigma, count=RANDOM_PORTFOLIOS)

    w_gmvp = pl.gmvp_weights(Sigma)
    gmvp = PortfolioOut(**inputs.portfolio(w_gmvp, _gmvp_checks(w_gmvp, Sigma, random_variances)))

    family = pl.mean_variance_family(mu, Sigma)
    lambdas = pl.risk_aversion_grid()
    points = []
    for lam in lambdas:
        w = family.weights(lam)
        checks = _mean_variance_checks(w, lam, family, mu, Sigma)
        points.append(
            MeanVariancePointOut(
                risk_aversion=float(lam), gamma=family.gamma(lam), **inputs.portfolio(w, checks)
            )
        )
    mean_variance = MeanVarianceOut(
        points=points,
        default_index=int(np.argmin(np.abs(np.log(lambdas / DEFAULT_RISK_AVERSION)))),
        tilt=family.tilt.tolist(),
        A=family.A,
        C=family.C,
    )

    min_norm = []
    for k, factor in enumerate(loadings.factors):
        w = pl.min_norm_weights(loadings.B, k)
        checks = _min_norm_checks(w, loadings.B, k, factor)
        min_norm.append(MinNormOut(factor=factor, factor_index=k, **inputs.portfolio(w, checks)))

    w_equal = np.full(len(mu), 1.0 / len(mu))
    equal_weight = PortfolioOut(**inputs.portfolio(w_equal, [_budget_check(w_equal)]))

    # 4. Assemble.
    factor_data_end = pl.load_factors(request.factor_model).index.max().date()
    return AnalysisOut(
        sample=SampleOut(
            requested=sample.requested,
            tickers=sample.tickers,
            dropped=sample.dropped,
            start=returns.index[0].date(),
            end=returns.index[-1].date(),
            days=sample.n_days,
        ),
        notices=[NoticeOut(code=n.code, message=n.message, level=n.level) for n in notices],
        assets=_assets(returns, mu, Sigma),
        growth=_growth(sample),
        estimates=EstimatesOut(
            mean_daily=mu.tolist(),
            covariance_daily=Sigma.tolist(),
            correlation=pl.correlation_from_covariance(Sigma).tolist(),
            condition_number=diagnostics.condition_number,
            min_eigenvalue=diagnostics.min_eigenvalue,
        ),
        factors=FactorsOut(
            model=request.factor_model,
            model_name=FACTOR_MODEL_NAMES[request.factor_model],
            names=list(loadings.factors),
            descriptions=[FACTOR_DESCRIPTIONS[f] for f in loadings.factors],
            loadings=loadings.B.tolist(),
            t_stats=loadings.t_stats.tolist(),
            alpha=(loadings.alpha * TRADING_DAYS).tolist(),
            r_squared=loadings.r_squared.tolist(),
            days=loadings.n_obs,
            start=loadings.start.date(),
            end=loadings.end.date(),
            data_end=factor_data_end,
            risk_free_rate=loadings.rf_daily * TRADING_DAYS,
        ),
        gmvp=gmvp,
        mean_variance=mean_variance,
        min_norm=min_norm,
        equal_weight=equal_weight,
        random_portfolios=[
            RiskReturnPoint(
                volatility=float(np.sqrt(v * TRADING_DAYS)), expected_return=float(m * TRADING_DAYS)
            )
            for m, v in zip(random_means, random_variances, strict=True)
        ],
    )
