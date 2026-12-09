"""Request and response bodies of the API.

Python uses snake_case; the JSON sent to the browser uses camelCase (``expected_return`` is
sent as ``expectedReturn``). All return and risk figures are decimals (0.12 = 12%) and are
annualised unless the field name says ``daily``.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

# Yahoo Finance symbols: letters, digits and . - ^ = (e.g. BRK-B, ^GSPC, EURUSD=X).
_TICKER_PATTERN = re.compile(r"^[A-Za-z0-9.\-^=]{1,15}$")


class ApiModel(BaseModel):
    """Base of every schema: camelCase JSON, snake_case Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
class SignInRequest(ApiModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=72)  # bcrypt reads at most 72 bytes


class ReviewLinkRequest(ApiModel):
    token: str = Field(min_length=10, max_length=2000)


class UserOut(ApiModel):
    id: int
    email: str
    name: str
    role: Literal["analyst", "reviewer", "admin"]


class SessionOut(ApiModel):
    access_token: str
    expires_at: datetime
    user: UserOut


# --------------------------------------------------------------------------- #
# Reference data for the interface
# --------------------------------------------------------------------------- #
class FactorOut(ApiModel):
    id: str  # e.g. "Mkt-RF"
    description: str  # plain-language meaning


class FactorModelOut(ApiModel):
    id: Literal["ff5"]
    name: str
    factors: list[FactorOut]
    data_start: date
    data_end: date


class LimitsOut(ApiModel):
    min_tickers: int
    max_tickers: int
    min_trading_days: int


class MetaOut(ApiModel):
    default_tickers: list[str]
    default_start: date
    default_end: date
    default_risk_aversion: float
    default_factor_model: Literal["ff5"]
    factor_models: list[FactorModelOut]
    limits: LimitsOut
    trading_days_per_year: int
    var_confidence: float


# --------------------------------------------------------------------------- #
# Analysis request
# --------------------------------------------------------------------------- #
class AnalysisRequest(ApiModel):
    tickers: list[str] = Field(min_length=1, max_length=100)
    start: date
    end: date
    factor_model: Literal["ff5"] = "ff5"  # FF5 only, as the professor asked

    @field_validator("tickers")
    @classmethod
    def _tickers_look_like_symbols(cls, tickers: list[str]) -> list[str]:
        bad = [t for t in tickers if not _TICKER_PATTERN.match(t.strip())]
        if bad:
            raise ValueError(f"These do not look like ticker symbols: {', '.join(bad)}.")
        return [t.strip().upper() for t in tickers]


# --------------------------------------------------------------------------- #
# Analysis response
# --------------------------------------------------------------------------- #
class NoticeOut(ApiModel):
    code: str
    message: str
    level: Literal["info", "warning"]


class CheckOut(ApiModel):
    """One verified property of a result, shown as a pass/fail indicator."""

    label: str  # what is verified, in plain language
    detail: str  # the measured value
    passed: bool


class MetricsOut(ApiModel):
    expected_return: float
    volatility: float
    sharpe_ratio: float | None
    value_at_risk: float
    expected_shortfall: float
    max_drawdown: float
    gross_leverage: float
    net_exposure: float
    short_positions: int
    confidence: float


class PortfolioOut(ApiModel):
    """Weights and everything needed to explain them. Lists follow the order of the tickers."""

    weights: list[float]
    metrics: MetricsOut
    exposures: list[float]  # Bᵀw: the portfolio's loading on each factor
    risk_contributions: list[float]  # each stock's share of portfolio variance (sums to 1)
    checks: list[CheckOut]


class GmvpOut(PortfolioOut):
    raw_weights: list[float]  # x = Σ⁻¹1, the solution of Σx = 1
    total: float  # 1ᵀΣ⁻¹1; the weights are x / total


class MinNormOut(PortfolioOut):
    factor: str  # the target factor, e.g. "SMB"
    factor_index: int
    gram: list[list[float]]  # BᵀB (K × K)
    multipliers: list[float]  # ν = (BᵀB)⁻¹e_k; the weights are Bν


class MeanVariancePointOut(PortfolioOut):
    risk_aversion: float  # λ
    gamma: float  # the budget multiplier γ = (A − λ)/C


class MeanVarianceOut(ApiModel):
    points: list[MeanVariancePointOut]  # one per λ, from aggressive (small λ) to cautious
    default_index: int  # the point shown first
    tilt: list[float]  # z: w(λ) = w_GMVP + z/λ
    A: float = Field(serialization_alias="A")  # 1ᵀΣ⁻¹μ   (letters kept as in the notebooks)
    C: float = Field(serialization_alias="C")  # 1ᵀΣ⁻¹1


class AssetOut(ApiModel):
    ticker: str
    expected_return: float
    volatility: float
    return_per_risk: float
    max_drawdown: float


class GrowthOut(ApiModel):
    """Growth of $1 invested in each stock (thinned to at most ~500 dates for charting)."""

    dates: list[date]
    series: dict[str, list[float]]


class EstimatesOut(ApiModel):
    mean_daily: list[float]  # μ
    covariance_daily: list[list[float]]  # Σ
    correlation: list[list[float]]
    condition_number: float
    min_eigenvalue: float


class RegressionSampleOut(ApiModel):
    """Evenly spaced days of the regression data (for scatter plots); daily decimals."""

    dates: list[date]
    factors: dict[str, list[float]]  # each factor's return on those days
    log_returns: dict[str, list[float]]  # each stock's daily log return R = ln(1 + r)


class FactorsOut(ApiModel):
    model: Literal["ff5"]
    model_name: str
    names: list[str]
    descriptions: list[str]
    loadings: list[list[float]]  # B, K × N: row k = factor k, column i = stock i
    t_stats: list[list[float]]  # robust t-statistics of B (K × N)
    alpha: list[float]  # annualised intercepts
    r_squared: list[float]
    days: int
    start: date
    end: date
    data_end: date  # last day covered by the Fama-French files
    risk_free_rate: float  # average annual T-bill rate over the regression window
    regression: RegressionSampleOut


class RiskReturnPoint(ApiModel):
    volatility: float
    expected_return: float


class PreviewOut(ApiModel):
    """The first trading days of the sample, to show how prices become returns."""

    dates: list[date]  # the day before the first return, then one date per return
    prices: dict[str, list[float]]  # adjusted close on each date
    returns: dict[str, list[float]]  # r_t = P_t / P_{t−1} − 1 (one fewer than prices)
    log_returns: dict[str, list[float]]  # ln(1 + r_t), used by the factor regressions


class SampleOut(ApiModel):
    requested: list[str]
    tickers: list[str]
    dropped: list[str]
    start: date
    end: date
    days: int
    preview: PreviewOut


class AnalysisOut(ApiModel):
    run_id: int | None = None
    sample: SampleOut
    notices: list[NoticeOut]
    assets: list[AssetOut]
    growth: GrowthOut
    estimates: EstimatesOut
    factors: FactorsOut
    gmvp: GmvpOut
    mean_variance: MeanVarianceOut
    min_norm: list[MinNormOut]
    equal_weight: PortfolioOut
    random_portfolios: list[RiskReturnPoint]


class RunSummaryOut(ApiModel):
    id: int
    created_at: datetime
    tickers: list[str]
    start: date
    end: date
    factor_model: str
    days: int


# --------------------------------------------------------------------------- #
# Source code shown in the interface's code windows
# --------------------------------------------------------------------------- #
class CodeBlockOut(ApiModel):
    name: str  # e.g. "gmvp_solution" or "MeanVarianceFamily.weights"
    file: str  # e.g. "src/portfolio_lib/portfolios.py"
    start_line: int  # line number of the first line of ``source`` in that file
    source: str


class CodeOut(ApiModel):
    topic: str
    blocks: list[CodeBlockOut]
