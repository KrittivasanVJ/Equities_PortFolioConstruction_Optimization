"""Price pipeline and cache: adjusted closes from yfinance -> daily simple returns.

Copied from notebook 02, Part 1 (cells 1a to 1d); behaviour, messages, warnings and docstrings are identical.
Pure: no printing; problems are signalled with ``warnings.warn`` or ``ValueError``.
"""
from __future__ import annotations

import gc
import logging
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

# The notebooks resolve these from the working directory; the library resolves them from the package location.
# They are module globals looked up at call time, so tests and callers can point them elsewhere.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CACHE_PATH = DATA_DIR / "prices.csv"


CACHE_TOLERANCE_DAYS = 4

MIN_TRADING_DAYS = 60

def clean_tickers(tickers):
    """Strip, upper-case and de-duplicate ticker symbols, preserving the original order.

    Args:
        tickers: a list of ticker strings, or a single ticker string.

    Returns:
        list[str]: the cleaned tickers in the user's order, without empty entries or duplicates.
    """
    if isinstance(tickers, str):
        tickers = [tickers]
    seen, out = set(), []
    for t in tickers:
        t = str(t).strip().upper()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def to_naive_dates(index):
    """Plain calendar dates: drop any time-zone and time-of-day information."""
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()


def read_cache(cache_path=None):
    """The cached price table, or an empty DataFrame if there is no (readable) cache yet.

    Args:
        cache_path: path of the CSV cache; None means the module's CACHE_PATH, looked up at call time
            (so changing CACHE_PATH later takes effect).

    Returns:
        pd.DataFrame: adjusted close prices (dates x tickers) sorted by date; empty if there is no usable cache.
    """
    path = Path(CACHE_PATH if cache_path is None else cache_path)
    if not path.exists():
        return pd.DataFrame()
    try:
        cache = pd.read_csv(path, index_col=0, parse_dates=True)
    except (ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        warnings.warn(f"Price cache {path.name} is unreadable ({exc}); ignoring it.", stacklevel=2)
        return pd.DataFrame()
    cache.index = to_naive_dates(cache.index)
    cache.index.name = "Date"
    return cache.sort_index()


def covers(column, start, end):
    """True if a cached price column spans [start, end] up to the holiday tolerance.

    Args:
        column: one ticker's cached prices (pd.Series indexed by date; NaN = no price).
        start, end: the requested period (pd.Timestamp).

    Returns:
        bool: True if the first price is at most CACHE_TOLERANCE_DAYS after `start` and the last price at most
        CACHE_TOLERANCE_DAYS before `end`.
    """
    s = column.dropna()
    if s.empty:
        return False
    tol = pd.Timedelta(days=CACHE_TOLERANCE_DAYS)
    return bool(s.index[0] <= start + tol and s.index[-1] >= end - tol)


def download_close(tickers, start, end):
    """Adjusted close prices for `tickers` over [start, end], both dates inclusive.

    Args:
        tickers: list of cleaned ticker symbols to download.
        start, end: first and last date wanted (anything pd.Timestamp accepts); `end` is included.

    Returns:
        pd.DataFrame: adjusted close prices (dates x tickers). Tickers with no data are absent;
        an empty DataFrame if nothing came back.
    """
    tickers = list(tickers)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    logger = logging.getLogger("yfinance")
    previous = logger.disabled
    logger.disabled = True                               # silence yfinance's own failed-download messages
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)
            raw = yf.download(tickers,
                              start=start.strftime("%Y-%m-%d"),
                              end=(end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),   # end is EXCLUSIVE in yfinance
                              auto_adjust=True,           # 'Close' = split- and dividend-adjusted price
                              progress=False)
            gc.collect()                                  # release yfinance's sqlite handles inside the filter
    finally:
        logger.disabled = previous
    if raw is None or raw.empty:
        return pd.DataFrame()
    close = raw["Close"]
    if isinstance(close, pd.Series):                      # defensive: single-ticker shape
        close = close.to_frame(tickers[0])
    close = close.dropna(axis=1, how="all")               # invalid tickers come back all-NaN
    close.index = to_naive_dates(close.index)
    close.index.name = "Date"
    return close


def _validate_request(tickers, start, end):
    """Step 1: clean the tickers and check the dates. Returns (tickers, start_ts, end_ts, end_eff)."""
    tickers = clean_tickers(tickers)
    if not tickers:
        raise ValueError("No tickers supplied.")
    start_ts, end_ts = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if start_ts >= end_ts:
        raise ValueError(f"Start date {start_ts.date()} must be before end date {end_ts.date()}.")
    today = pd.Timestamp.today().normalize()
    if start_ts > today:
        raise ValueError(f"Start date {start_ts.date()} is in the future.")
    end_eff = min(end_ts, today)                          # a future end can never be covered by the cache
    return tickers, start_ts, end_ts, end_eff


def _missing_from_cache(cache, tickers, start_ts, end_eff):
    """Step 2: the tickers that are not cached, or whose cached column does not cover the period."""
    return [t for t in tickers if t not in cache.columns or not covers(cache[t], start_ts, end_eff)]


def _download_and_merge(cache, need, start_ts, end_eff, cache_path):
    """Steps 3-5: download only the missing tickers, merge them into the cache file, report invalid ones.

    Returns (cache, invalid): the updated price table and the tickers for which no data came back.
    """
    if not need:
        return cache, []
    dl_start, dl_end = start_ts, end_eff                  # 3. union of the request and what we already hold
    for t in need:
        if t in cache.columns:
            held = cache[t].dropna()
            if not held.empty:
                dl_start, dl_end = min(dl_start, held.index[0]), max(dl_end, held.index[-1])
    fresh = download_close(need, dl_start, dl_end)
    invalid = [t for t in need if t not in fresh.columns]
    if invalid:                                           # 5. invalid tickers are reported, never cached
        warnings.warn(f"No price data returned for {invalid} (invalid ticker, delisted, or no data in range); "
                      f"dropped.", stacklevel=3)
    if not fresh.empty:
        # 4. Replace each refreshed ticker's WHOLE column; never splice old and new prices (different
        # adjustment bases would create a fake return at the seam). Other columns are untouched.
        cache = cache.drop(columns=[col for col in fresh.columns if col in cache.columns])
        cache = cache.join(fresh, how="outer").sort_index()
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache.to_csv(cache_path)
    return cache, invalid


def _slice_and_clean(cache, valid, tickers, start_ts, end_ts):
    """Steps 6-7: slice to the dates, drop tickers without prices, align, and compute daily simple returns."""
    prices = cache[valid].loc[start_ts:end_ts] if valid else pd.DataFrame()
    no_data = [t for t in valid if prices[t].dropna().empty]
    if no_data:
        warnings.warn(f"No prices for {no_data} between {start_ts.date()} and {end_ts.date()}; dropped.",
                      stacklevel=3)
        prices = prices.drop(columns=no_data)
    if prices.shape[1] < 2:
        raise ValueError(f"At least 2 tickers with data are needed; got {list(prices.columns)} "
                         f"from the request {tickers}.")

    first_valid = prices.apply(pd.Series.first_valid_index)
    returns = prices.pct_change(fill_method=None).dropna()      # 7. daily simple returns, fully aligned rows only
    late = [t for t in prices.columns if first_valid[t] > first_valid.min()]
    if late and not returns.empty:
        warnings.warn(f"Sample starts {returns.index[0].date()} instead of {first_valid.min().date()} because "
                      f"{late} have shorter price history.", stacklevel=3)
    return returns


def _check_sample_size(returns, start_ts, end_ts):
    """Step 8: enough days for a usable, invertible covariance matrix (raises ValueError otherwise)."""
    n_days, n_tickers = returns.shape
    if n_days < MIN_TRADING_DAYS:
        raise ValueError(f"Only {n_days} trading days of returns remain for {n_tickers} tickers in "
                         f"[{start_ts.date()}, {end_ts.date()}]; at least {MIN_TRADING_DAYS} are required. "
                         f"Widen the date range or remove tickers with short history.")
    if n_days <= n_tickers:
        raise ValueError(f"{n_days} trading days is not greater than the number of tickers ({n_tickers}); "
                         f"the covariance matrix would be singular. Use a longer range or fewer tickers.")


def load_returns(tickers, start, end, cache_path=None):
    """Daily simple returns of adjusted close prices for `tickers` over [start, end] (both inclusive).

    Args:
        tickers: ticker symbols (cleaned with clean_tickers; a single string is allowed).
        start, end: first and last date (anything pd.Timestamp accepts); `end` is included.
        cache_path: path of the CSV price cache; None means the module's CACHE_PATH, looked up at call time.

    Returns:
        pd.DataFrame: daily simple returns (dates x valid tickers, in the user's order), no missing values.

    Raises:
        ValueError: no tickers, START not before END, a future start, fewer than 2 tickers with data,
            fewer than MIN_TRADING_DAYS daily returns, or no more days than tickers.
    Problems that are not fatal (invalid tickers, a later sample start) are issued with warnings.warn.
    """
    cache_path = Path(CACHE_PATH if cache_path is None else cache_path)
    tickers, start_ts, end_ts, end_eff = _validate_request(tickers, start, end)          # 1. clean + check dates
    cache = read_cache(cache_path)
    need = _missing_from_cache(cache, tickers, start_ts, end_eff)                        # 2. what is missing?
    cache, invalid = _download_and_merge(cache, need, start_ts, end_eff, cache_path)     # 3-5. download + merge
    valid = [t for t in tickers if t not in invalid]
    returns = _slice_and_clean(cache, valid, tickers, start_ts, end_ts)                  # 6-7. slice, align, returns
    _check_sample_size(returns, start_ts, end_ts)                                        # 8. guards
    returns.index.name = "Date"
    return returns


def last_prices(tickers, end, cache_path=None):
    """The last cached adjusted close of each ticker on or before `end` (for turning weights into shares).

    Args:
        tickers: ticker symbols (cleaned with clean_tickers); they must already be in the cache.
        end: the last date to consider.
        cache_path: path of the CSV cache; None means the module's CACHE_PATH, looked up at call time.

    Returns:
        (prices, price_date, last_available): the prices (pd.Series) on the last date on or before `end` on which
        every ticker has a price, that date, and the last date on which every ticker has a price in the whole cache.

    Raises:
        ValueError: a ticker is not in the cache, or no common price exists on or before `end`.
    """
    tickers = clean_tickers(tickers)
    cache = read_cache(cache_path)
    missing = [t for t in tickers if t not in cache.columns]
    if missing:
        raise ValueError(f"No cached prices for {missing}; load their returns first.")
    common = cache[tickers].dropna()
    upto = common.loc[:pd.Timestamp(end)]
    if upto.empty:
        raise ValueError(f"No common cached price for {tickers} on or before {pd.Timestamp(end).date()}.")
    return upto.iloc[-1], upto.index[-1], common.index[-1]


def price_coverage(tickers, start, end, cache_path=None):
    """Each ticker's cached prices in [start, end] BEFORE alignment, and which tickers limit the common period.

    The notebooks' load step (02 to 05, steps 6-7) aligns the tickers on the dates where all of them have a price;
    this reports what each ticker has on its own, so the app can say why the common sample is shorter.

    Args:
        tickers: ticker symbols (cleaned with clean_tickers); they must already be in the cache.
        start, end: the requested period (both inclusive).
        cache_path: path of the CSV cache; None means the module's CACHE_PATH, looked up at call time.

    Returns:
        (table, start_limited_by, end_limited_by): table indexed by ticker with "first price" and "last price"
        (dates) and "price days" (number of prices in the period); the tickers whose first price is the latest
        (empty list if all tickers start on the same day) and those whose last price is the earliest (empty if
        all end on the same day).

    Raises:
        ValueError: a ticker is not in the cache.
    """
    tickers = clean_tickers(tickers)
    cache = read_cache(cache_path)
    missing = [t for t in tickers if t not in cache.columns]
    if missing:
        raise ValueError(f"No cached prices for {missing}; load their returns first.")
    prices = cache[tickers].loc[pd.Timestamp(start).normalize():pd.Timestamp(end).normalize()]
    first = prices.apply(pd.Series.first_valid_index)
    last = prices.apply(pd.Series.last_valid_index)
    table = pd.DataFrame({"first price": first, "last price": last, "price days": prices.count()})
    table.index.name = "ticker"
    start_limited_by = [t for t in tickers if first[t] == first.max()] if first.nunique() > 1 else []
    end_limited_by = [t for t in tickers if last[t] == last.min()] if last.nunique() > 1 else []
    return table, start_limited_by, end_limited_by


def log_returns(prices):
    """Daily log returns ln(P_t / P_{t-1}) of adjusted closes, dates x tickers.

    A day without both prices has no return: the first day (and any gap) is dropped, as for the simple returns in 1d.
    """
    return np.log(prices / prices.shift(1)).dropna()


def load_log_returns(tickers, start, end, cache_path=None):
    """Daily log returns of adjusted closes, as in notebook 04, step 1f.

    Runs load_returns (which brings the cache up to date and applies its checks and warnings), then computes
    ln(P_t / P_{t-1}) from the same cached prices over [start, end]; the dates are those of the simple returns.

    Returns:
        pd.DataFrame: daily log returns (dates x valid tickers, in the order load_returns returns them).
    """
    simple = load_returns(tickers, start, end, cache_path=cache_path)
    prices = read_cache(cache_path)[list(simple.columns)].loc[pd.Timestamp(start):pd.Timestamp(end)]
    logret = log_returns(prices)
    if not logret.index.equals(simple.index):
        raise ValueError("log and simple returns do not cover the same dates.")
    logret.index.name = "Date"
    return logret
