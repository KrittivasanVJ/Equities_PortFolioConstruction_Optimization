"""Price data: downloading adjusted close prices, and storing them between requests.

The two jobs are kept apart so each can be swapped independently:

* a **source** downloads prices (``download_adjusted_close`` uses Yahoo Finance via yfinance);
* a **store** keeps them so repeated requests never touch the network.
  ``CsvPriceStore`` is the notebook cache (``data/prices.csv``); the web service supplies a
  Postgres store with the same two methods, ``read`` and ``replace``.

Prices are always *adjusted* close prices: splits and dividends are folded into the price,
so the percentage change from one day to the next is the stock's true daily return.
"""

from __future__ import annotations

import contextlib
import gc
import logging
import warnings
from collections.abc import Callable, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Protocol

import pandas as pd
import yfinance as yf

# A price source maps (tickers, first date, last date) to adjusted close prices (dates × tickers).
PriceSource = Callable[[Sequence[str], pd.Timestamp, pd.Timestamp], pd.DataFrame]


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def normalize_tickers(tickers: str | Iterable[str]) -> list[str]:
    """Strip, upper-case and de-duplicate ticker symbols, preserving the user's order.

    Example: ``[" aapl", "MSFT", "AAPL", ""]`` becomes ``["AAPL", "MSFT"]``.
    """
    if isinstance(tickers, str):
        tickers = [tickers]
    seen: set[str] = set()
    out: list[str] = []
    for ticker in tickers:
        symbol = str(ticker).strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            out.append(symbol)
    return out


def to_naive_dates(index: Iterable) -> pd.DatetimeIndex:
    """Plain calendar dates: drop any time zone and time of day."""
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()


@contextlib.contextmanager
def _quiet_yfinance() -> Iterator[None]:
    """yfinance reports failed tickers through its own logger; keep it silent while downloading."""
    logger = logging.getLogger("yfinance")
    previous = logger.disabled
    logger.disabled = True
    try:
        yield
    finally:
        logger.disabled = previous


# --------------------------------------------------------------------------- #
# Source: Yahoo Finance
# --------------------------------------------------------------------------- #
def download_adjusted_close(
    tickers: Sequence[str], start: str | pd.Timestamp, end: str | pd.Timestamp
) -> pd.DataFrame:
    """Adjusted close prices for ``tickers``; both ``start`` and ``end`` are inclusive.

    Tickers for which Yahoo returns no data are simply absent from the result (the caller
    decides how to report them). Returns an empty frame if nothing came back.
    """
    tickers = list(tickers)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    with _quiet_yfinance(), warnings.catch_warnings():
        # yfinance leaves its internal sqlite connections to the garbage collector, which emits
        # "unclosed database" ResourceWarnings. They are not about the caller's data, so collect
        # now (inside this block) and drop them before they reach the user.
        warnings.simplefilter("ignore", ResourceWarning)
        raw = yf.download(
            tickers,
            start=start.strftime("%Y-%m-%d"),
            # yfinance treats `end` as EXCLUSIVE -> add a day so `end` itself is included.
            end=(end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            auto_adjust=True,  # 'Close' is then the split- and dividend-adjusted price
            progress=False,
        )
        gc.collect()
    if raw is None or raw.empty:
        return pd.DataFrame()

    close = raw["Close"]
    if isinstance(close, pd.Series):  # defensive: single-ticker shape
        close = close.to_frame(tickers[0])
    close = close.dropna(axis=1, how="all")  # an invalid ticker comes back as an all-empty column
    close.index = to_naive_dates(close.index)
    close.index.name = "Date"
    return close


# --------------------------------------------------------------------------- #
# Stores
# --------------------------------------------------------------------------- #
class PriceStore(Protocol):
    """Where downloaded prices are kept between requests."""

    def read(self, tickers: Sequence[str]) -> pd.DataFrame:
        """Stored adjusted close prices (dates × tickers) for whichever ``tickers`` are stored."""
        ...

    def replace(self, prices: pd.DataFrame) -> None:
        """Replace the *whole* stored history of every ticker (column) in ``prices``.

        Never splice old and new prices into one column: adjusted prices are back-adjusted
        every time a dividend or split occurs, so two downloads made at different times sit on
        different adjustment bases, and gluing them together would put a fake return at the seam.
        """
        ...


class CsvPriceStore:
    """The notebook cache: one wide CSV table, one row per trading day, one column per ticker."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _read_all(self) -> pd.DataFrame:
        if not self.path.exists():
            return pd.DataFrame()
        try:
            table = pd.read_csv(self.path, index_col=0, parse_dates=True)
        except (ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
            warnings.warn(
                f"Price cache {self.path.name} is unreadable ({exc}); ignoring it.", stacklevel=3
            )
            return pd.DataFrame()
        table.index = to_naive_dates(table.index)
        table.index.name = "Date"
        return table.sort_index()

    def read(self, tickers: Sequence[str]) -> pd.DataFrame:
        table = self._read_all()
        return table[[t for t in tickers if t in table.columns]]

    def replace(self, prices: pd.DataFrame) -> None:
        table = self._read_all()
        table = table.drop(columns=[c for c in prices.columns if c in table.columns])
        table = table.join(prices, how="outer").sort_index()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(self.path)


class MemoryPriceStore:
    """A store that lives in memory: for tests, and for scripts that should not write files."""

    def __init__(self, prices: pd.DataFrame | None = None) -> None:
        self._table = pd.DataFrame() if prices is None else prices.sort_index()

    def read(self, tickers: Sequence[str]) -> pd.DataFrame:
        return self._table[[t for t in tickers if t in self._table.columns]]

    def replace(self, prices: pd.DataFrame) -> None:
        kept = self._table.drop(columns=[c for c in prices.columns if c in self._table.columns])
        self._table = kept.join(prices, how="outer").sort_index()
