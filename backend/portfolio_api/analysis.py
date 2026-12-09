"""Run the engine for one request and assemble the explainable response.

Each portfolio is returned with the quantities that explain it (factor exposures, risk
contributions, the intermediate steps of its formula) and with checks that verify its defining
property. The interface can then show *why* the weights are what they are, and *that* they
are correct.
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
    GmvpOut,
    GrowthOut,
    MeanVarianceOut,
    MeanVariancePointOut,
    MetricsOut,
    MinNormOut,
    NoticeOut,
    PortfolioOut,
    PreviewOut,
    RegressionSampleOut,
    RiskReturnPoint,
    SampleOut,
)

MAX_CHART_POINTS = 500  # growth charts are thinned to about this many dates
REGRESSION_POINTS = 150  # days shown in the factor-regression scatter plots
PREVIEW_DAYS = 10  # first trading days shown when explaining how prices become returns
RANDOM_PORTFOLIOS = 600  # random fully invested portfolios on the frontier chart
EXACT = 1e-9  # tolerance for properties that hold exactly in theory
RELATIVE = 1e-8  # tolerance for comparisons relative to the size of the numbers compared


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
    # 1. Data: aligned daily simple returns of adjusted close prices.
    sample = pl.fetch_returns(request.tickers, request.start, request.end, store, source, today)

    # 2. Estimates: μ and Σ from simple returns; B from raw log returns (the professor's way).
    estimates = _estimate(sample, request.factor_model)

    # 3. The three portfolios, each with the checks that verify it.
    mu, Sigma = estimates.mu, estimates.Sigma
    random_means, random_variances = pl.random_portfolios(mu, Sigma, count=RANDOM_PORTFOLIOS)
    gmvp = _gmvp(estimates, random_variances)
    mean_variance = _mean_variance(estimates)
    min_norm = _min_norm(estimates)
    equal_weight = _equal_weight(estimates)

    # 4. The response: every number the interface shows, explained and verified.
    return AnalysisOut(
        sample=_sample_out(sample),
        notices=[
            NoticeOut(code=n.code, message=n.message, level=n.level) for n in estimates.notices
        ],
        assets=_assets(estimates),
        growth=_growth(sample),
        estimates=_estimates_out(estimates),
        factors=_factors_out(estimates, request.factor_model),
        gmvp=gmvp,
        mean_variance=mean_variance,
        min_norm=min_norm,
        equal_weight=equal_weight,
        random_portfolios=_risk_return_points(random_means, random_variances),
    )


# --------------------------------------------------------------------------- #
# Step 2: the estimates every portfolio is built from
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class _Estimates:
    """μ, Σ and the factor loadings B, with the notices raised while estimating them."""

    returns: pd.DataFrame
    mu: np.ndarray
    Sigma: np.ndarray
    diagnostics: pl.CovarianceDiagnostics
    loadings: pl.FactorLoadings
    notices: list[pl.Notice]

    def metrics(self, w: np.ndarray) -> MetricsOut:
        m = pl.portfolio_metrics(w, self.returns, self.mu, self.Sigma, self.loadings.rf_daily)
        return MetricsOut(
            expected_return=m.expected_return,
            volatility=m.volatility,
            sharpe_ratio=m.sharpe_ratio if np.isfinite(m.sharpe_ratio) else None,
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
            "exposures": (self.loadings.B @ w).tolist(),
            "risk_contributions": pl.risk_contributions(w, self.Sigma).tolist(),
            "checks": checks,
        }


def _estimate(sample: pl.ReturnsSample, factor_model: str) -> _Estimates:
    mu, Sigma = pl.estimate_moments(sample.returns)
    diagnostics = pl.covariance_diagnostics(Sigma)
    loadings, factor_notices = pl.estimate_factor_loadings(sample.returns, factor_model)
    notices = [*sample.notices, *factor_notices]
    if diagnostics.notice is not None:
        notices.append(diagnostics.notice)
    return _Estimates(sample.returns, mu, Sigma, diagnostics, loadings, notices)


# --------------------------------------------------------------------------- #
# Step 3: the portfolios
# --------------------------------------------------------------------------- #
def _gmvp(estimates: _Estimates, random_variances: np.ndarray) -> GmvpOut:
    solution = pl.gmvp_solution(estimates.Sigma)
    w = solution.weights
    return GmvpOut(
        raw_weights=solution.raw.tolist(),
        total=solution.total,
        **estimates.portfolio(w, _gmvp_checks(w, estimates.Sigma, random_variances)),
    )


def _mean_variance(estimates: _Estimates) -> MeanVarianceOut:
    mu, Sigma = estimates.mu, estimates.Sigma
    family = pl.mean_variance_family(mu, Sigma)
    lambdas = pl.risk_aversion_grid()
    points = []
    for lam in lambdas:
        w = family.weights(lam)
        checks = _mean_variance_checks(w, lam, family, mu, Sigma)
        points.append(
            MeanVariancePointOut(
                risk_aversion=float(lam),
                gamma=family.gamma(lam),
                **estimates.portfolio(w, checks),
            )
        )
    return MeanVarianceOut(
        points=points,
        default_index=int(np.argmin(np.abs(np.log(lambdas / DEFAULT_RISK_AVERSION)))),
        tilt=family.tilt.tolist(),
        A=family.A,
        C=family.C,
    )


def _min_norm(estimates: _Estimates) -> list[MinNormOut]:
    """One Minimum-Norm portfolio per factor, so the interface can switch targets instantly."""
    B = estimates.loadings.B
    portfolios = []
    for k, factor in enumerate(estimates.loadings.factors):
        solution = pl.min_norm_solution(B, k)
        w = solution.weights
        portfolios.append(
            MinNormOut(
                factor=factor,
                factor_index=k,
                gram=solution.gram.tolist(),
                multipliers=solution.multipliers.tolist(),
                **estimates.portfolio(w, _min_norm_checks(w, B, k, factor)),
            )
        )
    return portfolios


def _equal_weight(estimates: _Estimates) -> PortfolioOut:
    """The 1/N benchmark every portfolio is compared with."""
    n = len(estimates.mu)
    w = np.full(n, 1.0 / n)
    return PortfolioOut(**estimates.portfolio(w, [_budget_check(w)]))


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
    marginal = Sigma @ w  # (Σw)_i: how much a little more of stock i adds to the variance
    gap = float(np.ptp(marginal) / abs(marginal.mean()))
    variance = float(w @ Sigma @ w)
    lowest = float(random_variances.min())
    return [
        _budget_check(w),
        CheckOut(
            label="Every stock adds the same marginal risk",
            detail=f"largest relative difference {gap:.1e}",
            passed=gap < RELATIVE,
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
    gamma = family.gamma(lam)
    risk_term = lam * (Sigma @ w)
    deviation = float(np.abs(mu - risk_term - gamma).max())
    # Measured against the size of the terms compared, so the check also holds when μ ≈ 0.
    scale = max(float(np.abs(mu).max()), float(np.abs(risk_term).max()), abs(gamma))
    mean, variance = float(w @ mu), float(w @ Sigma @ w)
    frontier = _frontier_variance(family, mean) if family.D > 0 else variance
    return [
        _budget_check(w),
        CheckOut(
            label="Optimal: μ − λΣw equals γ for every stock",
            detail=f"largest deviation {deviation:.1e}",
            passed=deviation <= RELATIVE * scale,
        ),
        CheckOut(
            label="It lies on the efficient frontier",
            detail=f"variance off the frontier by {abs(variance - frontier) / variance:.1e}",
            passed=abs(variance - frontier) <= RELATIVE * variance,
        ),
    ]


def _min_norm_checks(w: np.ndarray, B: np.ndarray, k: int, factor: str) -> list[CheckOut]:
    exposures = B @ w
    others = np.delete(exposures, k)
    largest_other = float(np.abs(others).max()) if others.size else 0.0
    target = np.eye(B.shape[0])[k]
    reference, *_ = np.linalg.lstsq(B, target, rcond=None)  # an independent minimum-norm solver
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
# Step 4: the response
# --------------------------------------------------------------------------- #
def _thin(index: pd.DatetimeIndex, max_points: int) -> np.ndarray:
    """Positions of at most ~``max_points`` evenly spaced dates, always keeping the last."""
    step = max(1, int(np.ceil(len(index) / max_points)))
    positions = np.arange(0, len(index), step)
    return positions if positions[-1] == len(index) - 1 else np.append(positions, len(index) - 1)


def _preview(sample: pl.ReturnsSample) -> PreviewOut:
    """The first trading days: the prices and the returns computed from them."""
    returns = sample.returns.iloc[:PREVIEW_DAYS]
    rows = sample.prices.index.get_indexer(returns.index)  # where each return date sits
    gaps = np.flatnonzero(np.diff(rows) != 1)
    if gaps.size:  # a stock skipped a day: show only the days before the first gap
        rows, returns = rows[: gaps[0] + 1], returns.iloc[: gaps[0] + 1]
    prices = sample.prices.iloc[rows[0] - 1 : rows[-1] + 1]  # plus the day before the first return
    return PreviewOut(
        dates=[d.date() for d in prices.index],
        prices={t: prices[t].tolist() for t in returns.columns},
        returns={t: returns[t].tolist() for t in returns.columns},
        log_returns={t: np.log1p(returns[t]).tolist() for t in returns.columns},
    )


def _sample_out(sample: pl.ReturnsSample) -> SampleOut:
    return SampleOut(
        requested=sample.requested,
        tickers=sample.tickers,
        dropped=sample.dropped,
        start=sample.returns.index[0].date(),
        end=sample.returns.index[-1].date(),
        days=sample.n_days,
        preview=_preview(sample),
    )


def _assets(estimates: _Estimates) -> list[AssetOut]:
    volatility = np.sqrt(np.diag(estimates.Sigma) * TRADING_DAYS)
    expected = estimates.mu * TRADING_DAYS
    return [
        AssetOut(
            ticker=t,
            expected_return=float(expected[i]),
            volatility=float(volatility[i]),
            return_per_risk=float(expected[i] / volatility[i]),
            max_drawdown=pl.max_drawdown(estimates.returns[t].to_numpy()),
        )
        for i, t in enumerate(estimates.returns.columns)
    ]


def _growth(sample: pl.ReturnsSample) -> GrowthOut:
    growth = sample.growth()
    thinned = growth.iloc[_thin(growth.index, MAX_CHART_POINTS)]
    return GrowthOut(
        dates=[d.date() for d in thinned.index],
        series={t: thinned[t].round(6).tolist() for t in thinned.columns},
    )


def _estimates_out(estimates: _Estimates) -> EstimatesOut:
    return EstimatesOut(
        mean_daily=estimates.mu.tolist(),
        covariance_daily=estimates.Sigma.tolist(),
        correlation=pl.correlation_from_covariance(estimates.Sigma).tolist(),
        condition_number=estimates.diagnostics.condition_number,
        min_eigenvalue=estimates.diagnostics.min_eigenvalue,
    )


def _regression_sample(loadings: pl.FactorLoadings) -> RegressionSampleOut:
    keep = _thin(loadings.log_returns.index, REGRESSION_POINTS)
    returns, factors = loadings.log_returns.iloc[keep], loadings.factor_returns.iloc[keep]
    return RegressionSampleOut(
        dates=[d.date() for d in returns.index],
        factors={f: factors[f].tolist() for f in factors.columns},
        log_returns={t: returns[t].tolist() for t in returns.columns},
    )


def _factors_out(estimates: _Estimates, factor_model: str) -> FactorsOut:
    loadings = estimates.loadings
    return FactorsOut(
        model=factor_model,
        model_name=FACTOR_MODEL_NAMES[factor_model],
        names=list(loadings.factors),
        descriptions=[FACTOR_DESCRIPTIONS[f] for f in loadings.factors],
        loadings=loadings.B.tolist(),
        t_stats=loadings.t_stats.tolist(),
        alpha=(loadings.alpha * TRADING_DAYS).tolist(),
        r_squared=loadings.r_squared.tolist(),
        days=loadings.n_obs,
        start=loadings.start.date(),
        end=loadings.end.date(),
        data_end=pl.load_factors(factor_model).index.max().date(),
        risk_free_rate=loadings.rf_daily * TRADING_DAYS,
        regression=_regression_sample(loadings),
    )


def _risk_return_points(means: np.ndarray, variances: np.ndarray) -> list[RiskReturnPoint]:
    """Daily mean and variance → annual expected return and volatility, for the frontier chart."""
    return [
        RiskReturnPoint(
            volatility=float(np.sqrt(v * TRADING_DAYS)), expected_return=float(m * TRADING_DAYS)
        )
        for m, v in zip(means, variances, strict=True)
    ]
