"""The five Fama-French factors and every stock's factor loadings: the matrix B.

The Minimum-Norm portfolio needs B, which the guideline does not define. Following Lecture 2
and the professor's answers to the team, each stock's raw daily LOG return is regressed, with
an intercept, on the five Fama-French factors (FF5):

    R_{i,t} = α_i + β_i·MKT_t + s_i·SMB_t + h_i·HML_t + r_i·RMW_t + c_i·CMA_t + ε_{i,t},

where R_{i,t} = ln(P_t / P_{t−1}). RF is not subtracted, and it is not a regressor either: the
daily file records it to 0.01%, so over long stretches it is constant and cannot be told
apart from the intercept.

B is the K × N matrix of slopes, written as the professor writes it: row k holds every stock's
loading on factor k, column i is stock i. For portfolio weights w, Bw is the portfolio's
exposure to each factor.

(μ and Σ, used by the GMVP and Mean-Variance portfolios, stay on daily SIMPLE returns: only
simple returns add up exactly across the stocks of a portfolio.)

The factor files come from Kenneth French's data library (``data/factors/``). The files store
values in PERCENT; they are converted to decimals here. RF is the daily one-month T-bill return.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .config import FACTOR_DATA_DIR, MIN_TRADING_DAYS
from .diagnostics import Notice, PortfolioInputError

# --------------------------------------------------------------------------- #
# Models and their files
# --------------------------------------------------------------------------- #
# FF5 only, as the professor asked.
FACTOR_MODELS: dict[str, tuple[str, ...]] = {
    "ff5": ("Mkt-RF", "SMB", "HML", "RMW", "CMA"),
}

FACTOR_MODEL_NAMES: dict[str, str] = {
    "ff5": "Fama-French 5-factor",
}

# Plain-language description of every factor, used by the interface.
FACTOR_DESCRIPTIONS: dict[str, str] = {
    "Mkt-RF": "Market: the stock market's return above the risk-free rate.",
    "SMB": "Size: small companies minus big companies.",
    "HML": "Value: high book-to-market (value) minus low book-to-market (growth) companies.",
    "RMW": "Profitability: robust minus weak operating profitability.",
    "CMA": "Investment: conservative minus aggressive asset growth.",
}

_FACTOR_FILES: dict[str, str] = {
    "ff5": "F-F_Research_Data_5_Factors_2x3_daily.csv",
}


# --------------------------------------------------------------------------- #
# Reading the files
# --------------------------------------------------------------------------- #
def read_french_daily_csv(path: str | Path) -> pd.DataFrame:
    """Parse a Kenneth French daily CSV into decimals indexed by date.

    The files start with a few lines of text, then a header row (containing ``Mkt-RF``), then
    one row per day as ``YYYYMMDD, value, ...`` in percent, and may end with a copyright line.
    """
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        header_at = next(i for i, line in enumerate(lines) if "Mkt-RF" in line)
    except StopIteration:
        raise PortfolioInputError(f"{Path(path).name} has no 'Mkt-RF' header row.") from None
    columns = [c.strip() for c in lines[header_at].split(",")][1:]

    dates: list[str] = []
    rows: list[list[float]] = []
    for line in lines[header_at + 1 :]:
        parts = [p.strip() for p in line.split(",")]
        is_data_row = len(parts) == len(columns) + 1 and len(parts[0]) == 8 and parts[0].isdigit()
        if not is_data_row:
            if rows:
                break  # the table has ended (a blank line or the copyright notice)
            continue
        dates.append(parts[0])
        rows.append([float(value) for value in parts[1:]])

    table = pd.DataFrame(
        np.array(rows) / 100.0,  # percent -> decimal
        index=pd.to_datetime(dates, format="%Y%m%d"),
        columns=columns,
    )
    table.index.name = "Date"
    return table


def _factor_names(model: str) -> tuple[str, ...]:
    """The factor names of ``model``, or a clear error for an unknown model."""
    if model not in FACTOR_MODELS:
        raise PortfolioInputError(
            f"Unknown factor model {model!r}; use one of {list(FACTOR_MODELS)}."
        )
    return FACTOR_MODELS[model]


@lru_cache(maxsize=4)
def _load_factors_cached(model: str, data_dir: str) -> pd.DataFrame:
    return read_french_daily_csv(Path(data_dir) / _FACTOR_FILES[model])


def load_factors(model: str = "ff5", data_dir: str | Path = FACTOR_DATA_DIR) -> pd.DataFrame:
    """Daily factor returns (decimals) for ``model``, with the risk-free rate in column ``RF``."""
    names = _factor_names(model)
    table = _load_factors_cached(model, str(data_dir))
    return table[[*names, "RF"]].copy()  # a copy, so callers cannot alter the cached table


# --------------------------------------------------------------------------- #
# Regressions
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class FactorLoadings:
    """Each stock's estimated exposure to each factor.

    Attributes:
        model: ``"ff5"``.
        factors: the K factor names, in row order of ``B``.
        tickers: the N stocks, in column order of ``B``.
        B: slope coefficients, shape (K, N): row k = factor k, column i = stock i.
        alpha: daily intercepts α_i, shape (N,).
        t_stats: heteroskedasticity-robust (White HC1) t-statistics of the slopes, shape (K, N).
        r_squared: share of each stock's log-return variance explained by the factors, (N,).
        n_obs: number of days in the regressions.
        start, end: first and last day in the regressions.
        rf_daily: average daily risk-free rate over those days (for the Sharpe ratio).
        log_returns: what was explained: daily log returns R (days × stocks).
        factor_returns: what explains it: daily factor returns (days × factors).
    """

    model: str
    factors: tuple[str, ...]
    tickers: list[str]
    B: np.ndarray
    alpha: np.ndarray
    t_stats: np.ndarray
    r_squared: np.ndarray
    n_obs: int
    start: pd.Timestamp
    end: pd.Timestamp
    rf_daily: float
    log_returns: pd.DataFrame
    factor_returns: pd.DataFrame


def log_returns(returns: pd.DataFrame) -> pd.DataFrame:
    """Daily log returns R_t = ln(P_t / P_{t−1}) = ln(1 + r_t), from daily simple returns r_t."""
    return np.log1p(returns)


def _overlap_with_factors(
    returns: pd.DataFrame, table: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, list[Notice]]:
    """The stock returns and factor rows on the days both exist, and a notice if days are lost.

    Raises:
        PortfolioInputError: fewer than MIN_TRADING_DAYS days overlap.
    """
    # Align on dates, not on column names: real tickers such as RF (Regions Financial) or
    # CMA (Comerica) share names with factor columns.
    days = returns.index.intersection(table.index)
    coverage_end = table.index.max()

    notices: list[Notice] = []
    if returns.index.max() > coverage_end:
        notices.append(
            Notice(
                "factors_end_early",
                f"The Fama-French data ends on {coverage_end.date()}, so the factor loadings use "
                f"{len(days)} of the {len(returns)} days in the sample.",
            )
        )
    if len(days) < MIN_TRADING_DAYS:
        raise PortfolioInputError(
            f"Only {len(days)} days of the sample overlap with the Fama-French data (which ends "
            f"on {coverage_end.date()}); at least {MIN_TRADING_DAYS} are needed. Choose an "
            f"earlier period."
        )
    return returns.loc[days], table.loc[days], notices


def _design_matrix(factor_returns: pd.DataFrame) -> np.ndarray:
    """X = [1, f_1, …, f_K]: a column of ones for the intercept α, then one column per factor.

    Raises:
        PortfolioInputError: the columns are linearly dependent, so the loadings are not
            identified (OLS would return one arbitrary solution among infinitely many).
    """
    X = np.column_stack([np.ones(len(factor_returns)), factor_returns.to_numpy()])
    rank = int(np.linalg.matrix_rank(X))
    if rank < X.shape[1]:
        raise PortfolioInputError(
            f"The factor returns are linearly dependent over these {len(X)} days (rank {rank} "
            f"of {X.shape[1]}), so the stocks' loadings cannot be told apart. Choose a longer "
            f"period."
        )
    return X


def _ols(X: np.ndarray, Y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Least squares for every stock at once: coefficients (K+1 × N) and residuals (T × N)."""
    coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
    return coef, Y - X @ coef


def _robust_t_stats(X: np.ndarray, residuals: np.ndarray, coef: np.ndarray) -> np.ndarray:
    """White (HC1) heteroskedasticity-robust t-statistics of the coefficients, (K+1) × N.

    Daily returns are heteroskedastic (Lecture 2), so the classical formula would misstate how
    precisely each loading is known:

        Var(β̂) = (XᵀX)⁻¹ · Xᵀ diag(e²) X · (XᵀX)⁻¹ · T / (T − p)
    """
    n_obs, n_params = X.shape
    bread = np.linalg.solve(X.T @ X, np.eye(n_params))  # (XᵀX)⁻¹, solved against the identity
    t_stats = np.empty_like(coef)
    for i in range(residuals.shape[1]):
        scaled = X * residuals[:, [i]]  # row t of X multiplied by stock i's residual e_t
        covariance = bread @ (scaled.T @ scaled) @ bread * n_obs / (n_obs - n_params)
        t_stats[:, i] = coef[:, i] / np.sqrt(np.diag(covariance))
    return t_stats


def _r_squared(Y: np.ndarray, residuals: np.ndarray) -> np.ndarray:
    """Share of each column's variance explained by the regression: 1 − SS_resid / SS_total."""
    total = ((Y - Y.mean(axis=0)) ** 2).sum(axis=0)
    return 1.0 - (residuals**2).sum(axis=0) / total


def estimate_factor_loadings(
    returns: pd.DataFrame, model: str = "ff5", factors: pd.DataFrame | None = None
) -> tuple[FactorLoadings, list[Notice]]:
    """Regress every stock's daily log return on the five factors (one OLS per stock).

    Args:
        returns: daily simple returns, dates × tickers, no missing values.
        model: ``"ff5"``.
        factors: factor table (decimals, with ``RF``); loaded from ``data/factors`` if omitted.

    Returns:
        (FactorLoadings, notices). A notice is added when the factor data ends before the sample.

    Raises:
        PortfolioInputError: fewer than 60 days overlap with the factor data, or the factor
            returns are linearly dependent.
    """
    names = list(_factor_names(model))
    table = load_factors(model) if factors is None else factors
    stock_returns, factor_table, notices = _overlap_with_factors(returns, table)

    R = log_returns(stock_returns)  # ln(1 + r), RF not subtracted   (T × N)
    explanatory = factor_table[names]  # f_1 … f_K   (T × K)
    X = _design_matrix(explanatory)  # [1, f]   (T × K+1)
    Y = R.to_numpy()
    coef, residuals = _ols(X, Y)  # row 0 = α, rows 1… = B   (K+1 × N)
    t_stats = _robust_t_stats(X, residuals, coef)

    loadings = FactorLoadings(
        model=model,
        factors=tuple(names),
        tickers=list(returns.columns),
        B=coef[1:],
        alpha=coef[0],
        t_stats=t_stats[1:],
        r_squared=_r_squared(Y, residuals),
        n_obs=len(Y),
        start=R.index.min(),
        end=R.index.max(),
        rf_daily=float(factor_table["RF"].mean()),
        log_returns=R,
        factor_returns=explanatory,
    )
    return loadings, notices
