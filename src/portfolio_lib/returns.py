"""From ticker symbols and dates to a clean table of daily simple returns.

``fetch_returns`` runs the whole pipeline and returns a ``ReturnsSample`` (returns plus the
notices the user should see). ``load_returns`` is the original notebook-facing function: it
uses the CSV cache, re-raises notices as ``warnings.warn`` and returns only the table.

Pipeline:
    1. clean the tickers and check the dates;
    2. find tickers that are missing from the store, or whose stored history is too short;
    3. download only those, over the union of the request and what is already stored;
    4. slice to the requested dates and keep only days on which *every* stock has a price;
    5. daily simple returns  r_t = P_t / P_{t-1} - 1;
    6. guards: at least 2 stocks, at least 60 days, and more days than stocks.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import (
    CACHE_TOLERANCE_DAYS,
    DEFAULT_CACHE_PATH,
    MIN_TICKERS,
    MIN_TRADING_DAYS,
)
from .diagnostics import Notice, PortfolioInputError
from .prices import (
    CsvPriceStore,
    PriceSource,
    PriceStore,
    download_adjusted_close,
    normalize_tickers,
)


@dataclass(frozen=True)
class ReturnsSample:
    """Daily simple returns ready for estimation, and how they were obtained.

    Attributes:
        returns: daily simple returns, dates × tickers, no missing values.
        requested: the cleaned tickers as the user entered them (order preserved).
        dropped: requested tickers that were removed (no data, or no prices in the range).
        notices: non-fatal messages for the user (dropped tickers, a later start, ...).
        prices: the adjusted closes the returns were computed from (dates × tickers; may
            contain gaps on days a stock did not trade).
    """

    returns: pd.DataFrame
    requested: list[str]
    dropped: list[str] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)
    prices: pd.DataFrame | None = None

    @property
    def tickers(self) -> list[str]:
        """The tickers actually used, in the user's order."""
        return list(self.returns.columns)

    @property
    def n_days(self) -> int:
        """Number of daily returns (T)."""
        return len(self.returns)

    def growth(self) -> pd.DataFrame:
        """Growth of $1 invested at the start: the cumulative product of (1 + r_t)."""
        return (1.0 + self.returns).cumprod()


# --------------------------------------------------------------------------- #
# Pipeline steps
# --------------------------------------------------------------------------- #
def _validate_request(tickers, start, end, today: pd.Timestamp):
    """Step 1: clean the tickers and check the dates."""
    cleaned = normalize_tickers(tickers)
    if not cleaned:
        raise PortfolioInputError("No tickers supplied.")
    start_ts, end_ts = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if start_ts >= end_ts:
        raise PortfolioInputError(
            f"Start date {start_ts.date()} must be before end date {end_ts.date()}."
        )
    if start_ts > today:
        raise PortfolioInputError(f"Start date {start_ts.date()} is in the future.")
    end_effective = min(end_ts, today)  # a future end date can never be "covered" by the store
    return cleaned, start_ts, end_ts, end_effective


def _covers(column: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> bool:
    """True if a stored price column spans [start, end] (within the holiday tolerance)."""
    held = column.dropna()
    if held.empty:
        return False
    tolerance = pd.Timedelta(days=CACHE_TOLERANCE_DAYS)
    return bool(held.index[0] <= start + tolerance and held.index[-1] >= end - tolerance)


def _refresh_missing(
    store: PriceStore,
    source: PriceSource,
    tickers: list[str],
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> tuple[pd.DataFrame, list[str]]:
    """Steps 2-3: download what the store lacks; return (prices for `tickers`, invalid tickers)."""
    stored = store.read(tickers)
    need = [t for t in tickers if t not in stored.columns or not _covers(stored[t], start, end)]
    # A ticker whose history starts well after `start` (a recent listing) is never "covered",
    # so it is downloaded again on every request. That is acceptable for this project.
    if not need:
        return stored, []

    # Download over the UNION of the request and what is already stored for these tickers,
    # so a refreshed column is never shorter than the one it replaces.
    first, last = start, end
    for ticker in need:
        if ticker in stored.columns:
            held = stored[ticker].dropna()
            if not held.empty:
                first, last = min(first, held.index[0]), max(last, held.index[-1])

    fresh = source(need, first, last)
    invalid = [t for t in need if t not in fresh.columns]
    if not fresh.empty:
        store.replace(fresh)  # replaces each refreshed ticker's WHOLE history
        stored = stored.drop(columns=[c for c in fresh.columns if c in stored.columns])
        stored = stored.join(fresh, how="outer").sort_index()
    return stored, invalid


def _align_and_convert(
    prices: pd.DataFrame,
    valid: list[str],
    start: pd.Timestamp,
    end: pd.Timestamp,
    notices: list[Notice],
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Steps 4-5: slice, drop tickers without prices, align dates, compute simple returns.

    Returns (prices in the window, daily simple returns, tickers removed for lack of prices).
    """
    window = prices.reindex(columns=valid).loc[start:end]
    no_data = [t for t in valid if window[t].dropna().empty]
    if no_data:
        notices.append(
            Notice(
                "no_prices_in_range",
                f"No prices for {', '.join(no_data)} between {start.date()} and {end.date()}; "
                f"{'it was' if len(no_data) == 1 else 'they were'} removed.",
            )
        )
        window = window.drop(columns=no_data)
    if window.shape[1] < MIN_TICKERS:
        raise PortfolioInputError(
            f"At least {MIN_TICKERS} tickers with data are needed; got {list(window.columns)}."
        )

    first_valid = window.apply(pd.Series.first_valid_index)
    # fill_method=None: a return exists only where BOTH consecutive prices exist, so no multi-day
    # return is ever manufactured across a gap. dropna() then keeps only fully aligned days.
    returns = window.pct_change(fill_method=None).dropna()

    late = [t for t in window.columns if first_valid[t] > first_valid.min()]
    if late and not returns.empty:
        notices.append(
            Notice(
                "sample_shortened",
                f"The sample starts on {returns.index[0].date()} instead of "
                f"{first_valid.min().date()} because {', '.join(late)} "
                f"{'has' if len(late) == 1 else 'have'} a shorter price history.",
            )
        )
    return window, returns, no_data


def _check_sample_size(returns: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> None:
    """Step 6: enough days for a usable, invertible covariance matrix."""
    n_days, n_tickers = returns.shape
    if n_days < MIN_TRADING_DAYS:
        raise PortfolioInputError(
            f"Only {n_days} trading days of returns remain for {n_tickers} ticker(s) in "
            f"[{start.date()}, {end.date()}]; at least {MIN_TRADING_DAYS} are required. "
            f"Widen the date range or remove tickers with short history."
        )
    if n_days <= n_tickers:
        raise PortfolioInputError(
            f"{n_days} trading days is not greater than the number of tickers ({n_tickers}); "
            f"the covariance matrix would be singular. Use a longer date range or fewer tickers."
        )


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def fetch_returns(
    tickers: str | Iterable[str],
    start,
    end,
    store: PriceStore,
    source: PriceSource = download_adjusted_close,
    today: pd.Timestamp | None = None,
) -> ReturnsSample:
    """Daily simple returns of adjusted close prices for ``tickers`` over [start, end].

    Args:
        tickers: ticker symbols (cleaned: stripped, upper-cased, de-duplicated).
        start, end: first and last date, both inclusive (anything ``pd.Timestamp`` accepts).
        store: where prices are cached between requests.
        source: where missing prices are downloaded from (Yahoo Finance by default).
        today: the current date; injectable for tests. Defaults to today's date.

    Returns:
        ReturnsSample with the aligned returns and any notices for the user.

    Raises:
        PortfolioInputError: no usable tickers, bad dates, fewer than 2 stocks or 60 days,
            or no more days than stocks.
    """
    today = (today or pd.Timestamp.today()).normalize()
    requested, start_ts, end_ts, end_eff = _validate_request(tickers, start, end, today)
    notices: list[Notice] = []
    if end_ts > today:
        notices.append(
            Notice(
                "end_capped", f"The end date is in the future; data runs to {today.date()}.", "info"
            )
        )

    prices, invalid = _refresh_missing(store, source, requested, start_ts, end_eff)
    if invalid:
        notices.append(
            Notice(
                "tickers_dropped",
                f"No price data returned for {invalid} (invalid ticker, delisted, or no data in "
                f"range); dropped.",
            )
        )
    valid = [t for t in requested if t not in invalid]
    if not valid:
        raise PortfolioInputError(f"None of the requested tickers returned data: {requested}.")

    window, returns, no_data = _align_and_convert(prices, valid, start_ts, end_ts, notices)
    _check_sample_size(returns, start_ts, end_ts)
    returns.index.name = "Date"
    return ReturnsSample(
        returns=returns,
        requested=requested,
        dropped=invalid + no_data,
        notices=notices,
        prices=window,
    )


def load_returns(tickers, start, end, cache_path: str | Path | None = None) -> pd.DataFrame:
    """Notebook interface: like ``fetch_returns`` with the CSV cache, returning only the table.

    Prices are cached in ``data/prices.csv`` unless ``cache_path`` says otherwise. Notices are
    re-issued with ``warnings.warn`` so a notebook can record them; errors raise ``ValueError``.
    """
    store = CsvPriceStore(cache_path if cache_path is not None else DEFAULT_CACHE_PATH)
    sample = fetch_returns(tickers, start, end, store=store)
    for notice in sample.notices:
        if notice.level == "warning":
            warnings.warn(notice.message, stacklevel=2)
    return sample.returns
