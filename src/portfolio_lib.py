"""Compatibility layer for notebook 01 ONLY. Do not import it from the app or the tests.

Notebook 01 was written against an earlier version of this module and prints some of its exact messages. Everything
here is a thin layer over the ``portfolio`` package (``src/portfolio/``), except where notebook 01's output depends
on the older behaviour:

* ``load_returns`` reuses the package's request validation, cache lookup, download and merge steps, but keeps the
  older guards and messages (it accepts a single ticker, says "None of the requested tickers returned data" when
  nothing is valid, and words the sample-size errors as before);
* ``estimate_moments`` and ``gmvp`` are kept as they were (``gmvp`` with its original messages).

New code (the app, the tests) imports ``portfolio`` directly. Pure: no printing; problems are signalled with
``warnings.warn`` or ``ValueError``.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf  # noqa: F401  (notebook 01 patches portfolio_lib.yf.download; it is the same module object)

from portfolio import data as _data
from portfolio.data import (CACHE_TOLERANCE_DAYS, MIN_TRADING_DAYS, clean_tickers, covers, download_close,
                            read_cache, to_naive_dates)

DEFAULT_TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]
DEFAULT_START = "2021-01-01"
DEFAULT_END = "2025-12-31"
DEFAULT_CACHE_PATH = _data.CACHE_PATH

# Above this condition number the solve loses ~10 of the 16 digits of double precision.
ILL_CONDITIONED_THRESHOLD = 1e10

# Older names, kept as aliases of the package's identical functions.
download_adjusted_close = download_close
_normalize_tickers = clean_tickers
_to_naive_dates = to_naive_dates
_read_cache = read_cache
_covers = covers

__all__ = ["DEFAULT_TICKERS", "DEFAULT_START", "DEFAULT_END", "MIN_TRADING_DAYS", "CACHE_TOLERANCE_DAYS",
           "DEFAULT_CACHE_PATH", "ILL_CONDITIONED_THRESHOLD", "download_adjusted_close", "load_returns",
           "estimate_moments", "gmvp"]


def load_returns(tickers, start, end, cache_path=None) -> pd.DataFrame:
    """Daily simple returns of adjusted close prices for ``tickers`` over [start, end].

    * Prices are cached in ``data/prices.csv`` (one wide table, one column per ticker)
      and reused whenever the cache already covers the request.
    * Invalid / data-less tickers are dropped with a ``warnings.warn``.
    * Dates are inner-aligned across tickers; any row with a missing price is dropped.
    * Raises ``ValueError`` for no usable tickers, fewer than ``MIN_TRADING_DAYS`` (60)
      daily returns, or a sample where days <= tickers (Sigma would be singular).

    Returns a DataFrame indexed by date with one column per (valid) ticker.
    """
    cache_path = Path(cache_path) if cache_path is not None else DEFAULT_CACHE_PATH
    # 1-5: the package's steps (validation, cache lookup, download of what is missing, merge, invalid tickers)
    tickers, start_ts, end_ts, end_eff = _data._validate_request(tickers, start, end)
    cache = read_cache(cache_path)
    need = _data._missing_from_cache(cache, tickers, start_ts, end_eff)
    cache, invalid = _data._download_and_merge(cache, need, start_ts, end_eff, cache_path)

    # 6-8: notebook 01's original slicing, guards and messages
    valid = [t for t in tickers if t not in invalid]
    if not valid:
        raise ValueError(f"None of the requested tickers returned data: {tickers}.")
    prices = cache[valid].loc[start_ts:end_ts]
    no_data = [t for t in valid if prices[t].dropna().empty]
    if no_data:
        warnings.warn(f"No prices for {no_data} between {start_ts.date()} and {end_ts.date()}; dropped.",
                      stacklevel=2)
        prices = prices.drop(columns=no_data)
        if prices.shape[1] == 0:
            raise ValueError("No ticker has prices in the requested date range.")

    first_valid = prices.apply(pd.Series.first_valid_index)
    # fill_method=None: a return exists only where BOTH consecutive prices exist, so we never
    # manufacture a multi-day return across a gap. dropna() then keeps only fully aligned rows.
    returns = prices.pct_change(fill_method=None).dropna()

    late = [t for t in prices.columns if first_valid[t] > first_valid.min()]
    if late and not returns.empty:
        warnings.warn(
            f"Sample starts {returns.index[0].date()} instead of {first_valid.min().date()} because "
            f"{late} have shorter price history.",
            stacklevel=2,
        )

    n_days, n_tickers = returns.shape
    if n_days < MIN_TRADING_DAYS:
        raise ValueError(
            f"Only {n_days} trading days of returns remain for {n_tickers} ticker(s) in "
            f"[{start_ts.date()}, {end_ts.date()}]; at least {MIN_TRADING_DAYS} are required. "
            f"Widen the date range or remove tickers with short history."
        )
    if n_days <= n_tickers:
        raise ValueError(
            f"{n_days} trading days is not greater than the number of tickers ({n_tickers}); the "
            f"covariance matrix would be singular. Use a longer date range or fewer tickers."
        )

    returns.index.name = "Date"
    return returns


def estimate_moments(returns: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Sample mean vector and covariance matrix of **daily** returns.

    Returns ``(mu, Sigma)`` as numpy arrays of shape ``(N,)`` and ``(N, N)``. Not annualised
    (annualise for display only: mean x 252, volatility x sqrt(252)).
    """
    if not isinstance(returns, pd.DataFrame):
        raise TypeError("returns must be a pandas DataFrame (dates x tickers).")
    if returns.isna().any().any():
        raise ValueError("returns contains NaN values; drop or align them first.")
    if len(returns) < 2:
        raise ValueError("Need at least 2 observations to estimate a covariance matrix.")
    mu = returns.mean().to_numpy(dtype=float)
    Sigma = returns.cov().to_numpy(dtype=float)
    return mu, Sigma


def gmvp(Sigma) -> np.ndarray:
    """Global minimum-variance portfolio weights (kept with its original messages; new code uses
    ``portfolio.gmvp_weights``).

    Solves  min_w  w' Sigma w   s.t.  w' 1 = 1   in closed form:

        w = Sigma^{-1} 1 / (1' Sigma^{-1} 1)

    Weights are unconstrained (negative weights = short positions). ``Sigma`` is not required
    to be positive semi-definite here; pass a proper covariance matrix.

    Raises ``ValueError`` if ``Sigma`` is not square, not symmetric, contains non-finite values,
    or is (numerically) singular. Issues ``warnings.warn`` if it is ill-conditioned
    (condition number > 1e10), because the weights are then very sensitive to input noise.
    """
    S = np.asarray(Sigma, dtype=float)
    if S.ndim != 2 or S.shape[0] != S.shape[1] or S.shape[0] == 0:
        raise ValueError(f"Sigma must be a non-empty square matrix, got shape {S.shape}.")
    if not np.isfinite(S).all():
        raise ValueError("Sigma contains non-finite values (NaN or inf).")
    scale = float(np.abs(S).max())
    if scale == 0.0:
        raise ValueError("Sigma is the zero matrix (singular).")
    # Tolerance is relative to the matrix scale: daily covariances are ~1e-4, so np.allclose's
    # default atol=1e-8 would wave through visibly asymmetric matrices.
    if not np.allclose(S, S.T, rtol=1e-8, atol=1e-10 * scale):
        raise ValueError("Sigma must be symmetric.")

    cond = float(np.linalg.cond(S))
    if not np.isfinite(cond) or cond > 1.0 / np.finfo(float).eps:
        raise ValueError("Sigma is singular (or numerically singular); the GMVP is not defined. "
                         "Remove duplicate/collinear tickers or use a longer sample.")
    if cond > ILL_CONDITIONED_THRESHOLD:
        warnings.warn(f"Sigma is ill-conditioned (condition number {cond:.2e}); GMVP weights may be "
                      f"numerically unstable.", stacklevel=2)

    ones = np.ones(S.shape[0])
    try:
        x = np.linalg.solve(S, ones)          # x = Sigma^{-1} 1  (never form the inverse)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Sigma is singular; the GMVP is not defined.") from exc
    denom = float(x.sum())                    # 1' Sigma^{-1} 1
    if not np.isfinite(denom) or denom == 0.0:
        raise ValueError("1' Sigma^{-1} 1 is zero or non-finite; the GMVP is not defined.")
    return x / denom
