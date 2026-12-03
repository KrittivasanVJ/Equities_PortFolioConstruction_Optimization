"""Fama-French factors and every stock's factor loadings: the matrix B.

The Minimum-Norm portfolio needs B, which the guideline does not define. Lecture 2
("Application to Portfolio Construction") does: regress each stock's daily excess return on
the factors,

    r_{i,t} − RF_t = α_i + β_i·MKT_t + s_i·SMB_t + h_i·HML_t (+ r_i·RMW_t + c_i·CMA_t) + ε_{i,t},

and stack the slope coefficients into the N×K exposure matrix B (row i = stock i). For
portfolio weights w, Bᵀw is the portfolio's exposure to each factor.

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
FACTOR_MODELS: dict[str, tuple[str, ...]] = {
    "ff3": ("Mkt-RF", "SMB", "HML"),
    "ff5": ("Mkt-RF", "SMB", "HML", "RMW", "CMA"),
}

FACTOR_MODEL_NAMES: dict[str, str] = {
    "ff3": "Fama-French 3-factor",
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
    "ff3": "F-F_Research_Data_Factors_daily.csv",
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


def load_factors(model: str = "ff3", data_dir: str | Path = FACTOR_DATA_DIR) -> pd.DataFrame:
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
        model: ``"ff3"`` or ``"ff5"``.
        factors: the K factor names, in column order of ``B``.
        tickers: the N stocks, in row order of ``B``.
        B: slope coefficients, shape (N, K).
        alpha: daily intercepts α_i, shape (N,).
        t_stats: heteroskedasticity-robust (White HC1) t-statistics of the slopes, shape (N, K).
        r_squared: share of each stock's excess-return variance explained by the factors, (N,).
        n_obs: number of days in the regressions.
        start, end: first and last day in the regressions.
        rf_daily: average daily risk-free rate over those days.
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


def estimate_factor_loadings(
    returns: pd.DataFrame, model: str = "ff3", factors: pd.DataFrame | None = None
) -> tuple[FactorLoadings, list[Notice]]:
    """Regress every stock's daily excess return on the factors (one OLS per stock).

    Args:
        returns: daily simple returns, dates × tickers, no missing values.
        model: ``"ff3"`` or ``"ff5"``.
        factors: factor table (decimals, with ``RF``); loaded from ``data/factors`` if omitted.

    Returns:
        (FactorLoadings, notices). A notice is added when the factor data ends before the sample.

    Raises:
        PortfolioInputError: fewer than 60 days overlap with the factor data.
    """
    names = _factor_names(model)
    table = load_factors(model) if factors is None else factors

    # Align on dates, not on column names: real tickers such as RF (Regions Financial) or
    # CMA (Comerica) share names with factor columns.
    days = returns.index.intersection(table.index)
    stock_returns, factor_table = returns.loc[days], table.loc[days]

    notices: list[Notice] = []
    coverage_end = table.index.max()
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

    tickers = list(returns.columns)
    rf = factor_table["RF"].to_numpy()
    Y = stock_returns.to_numpy() - rf[:, None]  # excess (T × N)
    X = np.column_stack([np.ones(len(days)), factor_table[list(names)].to_numpy()])  # T × (K+1)
    n_obs, n_params = X.shape

    coef, *_ = np.linalg.lstsq(X, Y, rcond=None)  # (K+1) × N
    resid = Y - X @ coef

    # White (HC1) robust standard errors: daily returns are heteroskedastic (Lecture 2), so the
    # classical formula would misstate how precisely each loading is known.
    #   Var(β̂) = (XᵀX)⁻¹ · Xᵀ diag(e²) X · (XᵀX)⁻¹ · T / (T − p)
    # (XᵀX)⁻¹ is obtained by solving against the identity (a small, well-conditioned system).
    bread = np.linalg.solve(X.T @ X, np.eye(n_params))
    t_stats = np.empty_like(coef)
    for i in range(Y.shape[1]):
        meat = (X * resid[:, [i]]).T @ (X * resid[:, [i]])
        cov_i = bread @ meat @ bread * n_obs / (n_obs - n_params)
        t_stats[:, i] = coef[:, i] / np.sqrt(np.diag(cov_i))

    total = ((Y - Y.mean(axis=0)) ** 2).sum(axis=0)
    r_squared = 1.0 - (resid**2).sum(axis=0) / total

    loadings = FactorLoadings(
        model=model,
        factors=tuple(names),
        tickers=tickers,
        B=coef[1:].T,
        alpha=coef[0],
        t_stats=t_stats[1:].T,
        r_squared=r_squared,
        n_obs=n_obs,
        start=days.min(),
        end=days.max(),
        rf_daily=float(rf.mean()),
    )
    return loadings, notices
