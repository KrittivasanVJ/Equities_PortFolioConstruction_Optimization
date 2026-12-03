"""Shared test fixtures: synthetic prices and a fake price source (no network access)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_prices(
    tickers: list[str],
    start: str = "2021-01-04",
    periods: int = 750,
    seed: int = 0,
    listed_from: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Synthetic adjusted close prices: correlated random walks on business days.

    Every stock loads on one common "market" shock (betas from 0.6 to 1.4) plus its own noise,
    which gives the positive correlations typical of real stocks. ``listed_from`` blanks a
    stock's prices before a date, imitating a later listing.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=periods)
    betas = np.linspace(0.6, 1.4, len(tickers))
    market = rng.normal(0.0004, 0.010, size=(periods, 1))
    own = rng.normal(0.0002, 0.012, size=(periods, len(tickers)))
    prices = 100.0 * np.cumprod(1.0 + market * betas + own, axis=0)
    table = pd.DataFrame(prices, index=dates, columns=tickers)
    for ticker, first_day in (listed_from or {}).items():
        table.loc[table.index < pd.Timestamp(first_day), ticker] = np.nan
    table.index.name = "Date"
    return table


class FakeSource:
    """A price source that serves a fixed table and records every request it receives."""

    def __init__(self, table: pd.DataFrame) -> None:
        self.table = table
        self.calls: list[list[str]] = []

    def __call__(self, tickers, start, end) -> pd.DataFrame:
        self.calls.append(list(tickers))
        columns = [t for t in tickers if t in self.table.columns]
        return self.table.loc[start:end, columns].dropna(axis=1, how="all")


@pytest.fixture
def tickers() -> list[str]:
    return ["AAA", "BBB", "CCC", "DDD", "EEE"]


@pytest.fixture
def prices(tickers) -> pd.DataFrame:
    return make_prices(tickers)


@pytest.fixture
def source(prices) -> FakeSource:
    return FakeSource(prices)


@pytest.fixture
def today() -> pd.Timestamp:
    return pd.Timestamp("2026-12-01")
