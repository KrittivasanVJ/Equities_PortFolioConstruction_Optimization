"""Shared test setup: one import name (`portfolio`, with src/ on sys.path), offline, never writing to data/."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))          # the library is imported as `portfolio` (never as `src.portfolio`)

import portfolio as pf  # noqa: E402
import yfinance  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "prices_default.csv"
GOLDEN = ROOT / "tests" / "golden"
DEFAULT_TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]
DEFAULT_START, DEFAULT_END = "2021-01-01", "2025-12-31"


def _hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).glob("*")) if p.is_file()}


def _no_network(*args, **kwargs):
    raise RuntimeError("tests run offline: yfinance.download is disabled")


@pytest.fixture(scope="session", autouse=True)
def offline_and_data_untouched():
    """Disable downloads for the whole session and prove that nothing under data/ (or the fixture) is written."""
    before = _hashes(ROOT / "data"), _hashes(FIXTURE.parent)
    original = yfinance.download
    yfinance.download = _no_network
    try:
        yield
    finally:
        yfinance.download = original
    assert (_hashes(ROOT / "data"), _hashes(FIXTURE.parent)) == before, "a test modified data/ or tests/fixtures/"


@pytest.fixture(scope="session")
def cache_copy(tmp_path_factory):
    """A private copy of the price fixture, used as the cache (load_returns never needs to download from it)."""
    path = tmp_path_factory.mktemp("cache") / "prices.csv"
    shutil.copy(FIXTURE, path)
    return path


@pytest.fixture(scope="session")
def returns(cache_copy):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = pf.load_returns(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=cache_copy)
    assert caught == [], [str(w.message) for w in caught]
    return r


@pytest.fixture(scope="session")
def moments(returns):
    return returns.mean().to_numpy(), returns.cov().to_numpy()


@pytest.fixture(scope="session")
def log_returns(cache_copy):
    """Daily log returns of the fixture prices (notebook 04's minimum-norm input), first day dropped."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        lr = pf.load_log_returns(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=cache_copy)
    assert caught == [], [str(w.message) for w in caught]
    return lr


@pytest.fixture(scope="session")
def factor_data(log_returns):
    """The five FF5 factors, RF and the log returns on their common dates (the committed FF5 file, read only)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")          # dates without factor data are dropped (04's warning)
        return pf.factor_inputs(log_returns)


@pytest.fixture(scope="session")
def golden():
    return {name: json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
            for name in ["gmvp", "mv", "min_norm", "backtest"]}
