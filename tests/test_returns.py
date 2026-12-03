"""The data pipeline: caching, alignment, notices and guards."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pytest

import portfolio_lib as pl
from conftest import FakeSource, make_prices
from portfolio_lib import MemoryPriceStore, PortfolioInputError, fetch_returns

START, END = "2021-01-04", "2023-11-30"


def test_returns_are_simple_aligned_and_inclusive(tickers, prices, source, today):
    sample = fetch_returns(tickers, START, END, MemoryPriceStore(), source, today)

    expected = prices.loc[START:END].pct_change(fill_method=None).dropna()
    pd.testing.assert_frame_equal(sample.returns, expected, check_names=False, check_freq=False)
    assert sample.tickers == tickers
    assert sample.returns.index[-1] == prices.loc[:END].index[-1]  # the end date is included
    assert sample.notices == []


def test_second_request_is_served_from_the_store(tickers, source, today):
    store = MemoryPriceStore()
    fetch_returns(tickers, START, END, store, source, today)
    fetch_returns(tickers[::-1], "2022-01-03", "2022-12-30", store, source, today)
    assert len(source.calls) == 1  # the sub-range and the reordered request used the cache


def test_tickers_are_cleaned(tickers, source, today):
    messy = [" aaa", "BBB", "aaa", "", "ccc "]
    sample = fetch_returns(messy, START, END, MemoryPriceStore(), source, today)
    assert sample.requested == ["AAA", "BBB", "CCC"]


def test_invalid_ticker_is_dropped_with_a_notice_and_never_stored(tickers, source, today):
    store = MemoryPriceStore()
    sample = fetch_returns([*tickers, "ZZZZ123"], START, END, store, source, today)
    assert "ZZZZ123" not in sample.tickers
    assert sample.dropped == ["ZZZZ123"]
    assert [n.code for n in sample.notices] == ["tickers_dropped"]
    assert "ZZZZ123" not in store.read(["ZZZZ123"]).columns


def test_all_invalid_tickers_raise(source, today):
    with pytest.raises(PortfolioInputError, match="None of the requested tickers"):
        fetch_returns(["ZZZZ123"], START, END, MemoryPriceStore(), source, today)


def test_a_later_listing_shortens_the_sample_with_a_notice(today):
    table = make_prices(["AAA", "BBB", "NEW"], listed_from={"NEW": "2022-06-01"})
    sample = fetch_returns(
        ["AAA", "BBB", "NEW"], START, END, MemoryPriceStore(), FakeSource(table), today
    )
    assert sample.returns.index[0] >= pd.Timestamp("2022-06-01")
    assert [n.code for n in sample.notices] == ["sample_shortened"]


def test_future_end_date_is_capped_with_an_info_notice(tickers, prices, today):
    table = make_prices(tickers, start="2026-01-02", periods=230)
    sample = fetch_returns(
        tickers, "2026-01-02", "2027-06-30", MemoryPriceStore(), FakeSource(table), today
    )
    notice = sample.notices[0]
    assert (notice.code, notice.level) == ("end_capped", "info")


@pytest.mark.parametrize(
    ("tickers_", "start", "end", "message"),
    [
        (["AAA", "BBB"], "2023-06-01", "2023-01-01", "must be before"),
        (["AAA", "BBB"], "2023-10-02", "2023-11-30", "at least 60"),
        (["AAA"], START, END, "At least 2 tickers"),
        ([], START, END, "No tickers"),
    ],
)
def test_guards(tickers_, start, end, message, source, today):
    with pytest.raises(PortfolioInputError, match=message):
        fetch_returns(tickers_, start, end, MemoryPriceStore(), source, today)


def test_more_days_than_stocks_is_required(today):
    names = [f"T{i:03d}" for i in range(70)]
    table = make_prices(names, start="2024-01-02", periods=66)  # 65 returns for 70 stocks
    with pytest.raises(PortfolioInputError, match="not greater than"):
        fetch_returns(
            names, "2024-01-02", table.index[-1], MemoryPriceStore(), FakeSource(table), today
        )


def test_refresh_replaces_a_whole_column_and_never_splices(tickers, today):
    # The store holds an OLD download (a different adjustment basis) that is too short.
    old = make_prices(tickers, periods=300, seed=1)
    store = MemoryPriceStore(old)
    new = make_prices(tickers, periods=750, seed=2)
    fetch_returns(tickers, START, END, store, FakeSource(new), today)
    stored = store.read(tickers)
    pd.testing.assert_frame_equal(stored.loc[START:END], new.loc[START:END], check_freq=False)


def test_load_returns_keeps_the_notebook_interface(tmp_path, tickers, prices, monkeypatch):
    """`load_returns` (used by notebook 01) still downloads through `yf.download`, caches to CSV
    and turns notices into `warnings.warn`."""

    def fake_download(symbols, start, end, **_):
        table = prices.loc[start:end].reindex(columns=symbols)  # unknown tickers -> NaN columns
        return pd.concat({"Close": table}, axis=1)  # yfinance's (field, ticker) shape

    monkeypatch.setattr(pl.yf, "download", fake_download)
    cache = tmp_path / "prices.csv"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        returns = pl.load_returns([*tickers, "ZZZZ123"], START, END, cache_path=cache)
    assert list(returns.columns) == tickers
    assert any("ZZZZ123" in str(w.message) for w in caught)
    assert cache.exists() and "ZZZZ123" not in pd.read_csv(cache, nrows=0).columns
    assert np.isfinite(returns.to_numpy()).all()
