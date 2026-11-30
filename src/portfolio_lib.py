"""Reusable data-loading and moment-estimation logic for the portfolio project.

This module is deliberately *pure*: it never prints. Anything the caller should
know about (dropped tickers, trimmed samples) is raised through
``warnings.warn`` so a notebook can record it with ``warnings.catch_warnings``
and the Streamlit app can capture and display it. Unrecoverable problems raise
``ValueError``.

Conventions (see CLAUDE.md): adjusted close prices, daily simple returns,
daily moments (annualise only for display).
"""
from __future__ import annotations

import contextlib
import gc
import logging
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

DEFAULT_TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]
DEFAULT_START = "2021-01-01"
DEFAULT_END = "2025-12-31"

MIN_TRADING_DAYS = 60
# A cached column "covers" a request if its first/last price is within this many
# calendar days of the requested start/end (absorbs weekends and market holidays).
CACHE_TOLERANCE_DAYS = 4
DEFAULT_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "prices.csv"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _normalize_tickers(tickers) -> list[str]:
    """Strip, upper-case and de-duplicate while preserving order."""
    if isinstance(tickers, str):
        tickers = [tickers]
    seen, out = set(), []
    for t in tickers:
        t = str(t).strip().upper()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


@contextlib.contextmanager
def _quiet_yfinance():
    """yfinance reports failed tickers through its own logger; keep this module silent."""
    logger = logging.getLogger("yfinance")
    previous = logger.disabled
    logger.disabled = True
    try:
        yield
    finally:
        logger.disabled = previous


def _to_naive_dates(index: pd.Index) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()


def download_adjusted_close(tickers, start, end) -> pd.DataFrame:
    """Adjusted close prices for ``tickers``; both ``start`` and ``end`` are inclusive.

    Tickers for which Yahoo returns no data are simply absent from the result
    (the caller decides how to report them). Returns an empty frame if nothing came back.
    """
    tickers = list(tickers)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    with _quiet_yfinance(), warnings.catch_warnings():
        # yfinance leaves its internal tz-cache sqlite connections to the garbage collector,
        # which emits "unclosed database" ResourceWarnings. They are not about the caller's
        # data, so collect now (inside this block) and drop them before they reach the app.
        warnings.simplefilter("ignore", ResourceWarning)
        raw = yf.download(
            tickers,
            start=start.strftime("%Y-%m-%d"),
            # yfinance treats `end` as EXCLUSIVE -> add a day so `end` itself is included.
            end=(end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            auto_adjust=True,  # explicit: 'Close' is then the split/dividend-adjusted price
            progress=False,
        )
        gc.collect()
    if raw is None or raw.empty:
        return pd.DataFrame()

    close = raw["Close"]
    if isinstance(close, pd.Series):  # defensive: single-ticker shape
        close = close.to_frame(tickers[0])
    close = close.dropna(axis=1, how="all")
    close.index = _to_naive_dates(close.index)
    close.index.name = "Date"
    return close


def _read_cache(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        cache = pd.read_csv(path, index_col=0, parse_dates=True)
    except (ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        warnings.warn(f"Price cache {path.name} is unreadable ({exc}); ignoring it.", stacklevel=3)
        return pd.DataFrame()
    cache.index = _to_naive_dates(cache.index)
    cache.index.name = "Date"
    return cache.sort_index()


def _covers(column: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> bool:
    """True if a cached price column spans [start, end] (within the holiday tolerance)."""
    s = column.dropna()
    if s.empty:
        return False
    tol = pd.Timedelta(days=CACHE_TOLERANCE_DAYS)
    return bool(s.index[0] <= start + tol and s.index[-1] >= end - tol)


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #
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

    tickers = _normalize_tickers(tickers)
    if not tickers:
        raise ValueError("No tickers supplied.")
    start_ts, end_ts = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if start_ts >= end_ts:
        raise ValueError(f"Start date {start_ts.date()} must be before end date {end_ts.date()}.")
    today = pd.Timestamp.today().normalize()
    if start_ts > today:
        raise ValueError(f"Start date {start_ts.date()} is in the future.")
    end_eff = min(end_ts, today)  # a future end date can never be "covered" by the cache

    # ---- cache lookup -------------------------------------------------------
    cache = _read_cache(cache_path)
    need = [t for t in tickers if t not in cache.columns or not _covers(cache[t], start_ts, end_eff)]
    # NOTE: a ticker whose history starts well after `start` (e.g. a recent IPO) is never
    # "covered", so it is re-downloaded on every call. That is acceptable for this project.

    invalid: list[str] = []
    if need:
        # Download over the UNION of the requested range and what we already hold for these
        # tickers, so the replacement column is never shorter than the one it replaces.
        dl_start, dl_end = start_ts, end_eff
        for t in need:
            if t in cache.columns:
                held = cache[t].dropna()
                if not held.empty:
                    dl_start, dl_end = min(dl_start, held.index[0]), max(dl_end, held.index[-1])

        fresh = download_adjusted_close(need, dl_start, dl_end)
        invalid = [t for t in need if t not in fresh.columns]
        if invalid:
            warnings.warn(
                f"No price data returned for {invalid} (invalid ticker, delisted, or no data in "
                f"range); dropped.",
                stacklevel=2,
            )
        if not fresh.empty:
            # Replace each refreshed ticker's WHOLE column; never splice old and new prices.
            # Adjusted prices are back-adjusted every time a dividend/split occurs, so two
            # downloads made at different times sit on different adjustment bases. Gluing them
            # together would put a fake jump (a spurious return) at the seam.
            cache = cache.drop(columns=[c for c in fresh.columns if c in cache.columns])
            cache = cache.join(fresh, how="outer").sort_index()
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache.to_csv(cache_path)

    valid = [t for t in tickers if t not in invalid]
    if not valid:
        raise ValueError(f"None of the requested tickers returned data: {tickers}.")

    # ---- slice, align, convert to returns -----------------------------------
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

    # ---- guards --------------------------------------------------------------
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


# Above this condition number the solve loses ~10 of the 16 digits of double precision.
ILL_CONDITIONED_THRESHOLD = 1e10


def gmvp(Sigma) -> np.ndarray:
    """Global minimum-variance portfolio weights.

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
