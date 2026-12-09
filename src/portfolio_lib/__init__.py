"""portfolio_lib — the portfolio construction engine (INFO 7374, Equities).

One library, used by the notebooks and by the web service alike, so a formula is
implemented exactly once.

Modules
    config        defaults and conventions (daily data, 252 trading days, guards)
    diagnostics   PortfolioInputError and Notice (how problems are reported)
    prices        downloading adjusted close prices and storing them
    returns       tickers + dates → aligned daily simple returns
    estimation    μ, Σ, correlations and the conditioning of Σ
    factors       the five Fama-French factors and the factor-loading matrix B (K×N)
    portfolios    Minimum-Norm, GMVP and Mean-Variance weights (closed form)
    metrics       return, volatility, Sharpe ratio, VaR, Expected Shortfall, drawdown
    frontier      the λ sweep along the efficient frontier, and random portfolios

Conventions: adjusted close prices; daily simple returns for μ and Σ and raw daily log
returns for the factor regressions (as the professor specified); daily moments (annualise only
for display); short selling allowed; ``np.linalg.solve`` instead of matrix inverses; and "1"
in the formulas is the vector of ones.
"""

import yfinance as yf  # noqa: F401  (re-exported: notebook 01 patches `portfolio_lib.yf.download`)

from .config import (
    CACHE_TOLERANCE_DAYS,
    DEFAULT_CACHE_PATH,
    DEFAULT_END,
    DEFAULT_FACTOR_MODEL,
    DEFAULT_RISK_AVERSION,
    DEFAULT_START,
    DEFAULT_TICKERS,
    ILL_CONDITIONED_THRESHOLD,
    MIN_TICKERS,
    MIN_TRADING_DAYS,
    TRADING_DAYS,
    VAR_CONFIDENCE,
)
from .diagnostics import Notice, PortfolioInputError
from .estimation import (
    CovarianceDiagnostics,
    correlation_from_covariance,
    covariance_diagnostics,
    estimate_moments,
)
from .factors import (
    FACTOR_DESCRIPTIONS,
    FACTOR_MODEL_NAMES,
    FACTOR_MODELS,
    FactorLoadings,
    estimate_factor_loadings,
    load_factors,
    log_returns,
    read_french_daily_csv,
)
from .frontier import frontier_points, random_portfolios, risk_aversion_grid
from .metrics import (
    PortfolioMetrics,
    historical_var_es,
    max_drawdown,
    portfolio_daily_returns,
    portfolio_metrics,
    risk_contributions,
)
from .portfolios import (
    GmvpSolution,
    MeanVarianceFamily,
    MinNormSolution,
    gmvp_solution,
    gmvp_weights,
    mean_variance_family,
    mean_variance_weights,
    min_norm_solution,
    min_norm_weights,
)
from .prices import (
    CsvPriceStore,
    MemoryPriceStore,
    PriceSource,
    PriceStore,
    download_adjusted_close,
    normalize_tickers,
)
from .returns import ReturnsSample, fetch_returns, load_returns

# The original single-module API called the GMVP function `gmvp`.
gmvp = gmvp_weights

__all__ = [
    "CACHE_TOLERANCE_DAYS",
    "DEFAULT_CACHE_PATH",
    "DEFAULT_END",
    "DEFAULT_FACTOR_MODEL",
    "DEFAULT_RISK_AVERSION",
    "DEFAULT_START",
    "DEFAULT_TICKERS",
    "FACTOR_DESCRIPTIONS",
    "FACTOR_MODELS",
    "FACTOR_MODEL_NAMES",
    "ILL_CONDITIONED_THRESHOLD",
    "MIN_TICKERS",
    "MIN_TRADING_DAYS",
    "TRADING_DAYS",
    "VAR_CONFIDENCE",
    "CovarianceDiagnostics",
    "CsvPriceStore",
    "FactorLoadings",
    "GmvpSolution",
    "MeanVarianceFamily",
    "MemoryPriceStore",
    "MinNormSolution",
    "Notice",
    "PortfolioInputError",
    "PortfolioMetrics",
    "PriceSource",
    "PriceStore",
    "ReturnsSample",
    "correlation_from_covariance",
    "covariance_diagnostics",
    "download_adjusted_close",
    "estimate_factor_loadings",
    "estimate_moments",
    "fetch_returns",
    "frontier_points",
    "gmvp",
    "gmvp_solution",
    "gmvp_weights",
    "historical_var_es",
    "load_factors",
    "load_returns",
    "log_returns",
    "max_drawdown",
    "mean_variance_family",
    "mean_variance_weights",
    "min_norm_solution",
    "min_norm_weights",
    "normalize_tickers",
    "portfolio_daily_returns",
    "portfolio_metrics",
    "random_portfolios",
    "read_french_daily_csv",
    "risk_aversion_grid",
    "risk_contributions",
]
