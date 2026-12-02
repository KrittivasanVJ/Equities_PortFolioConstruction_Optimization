"""Tests for the Streamlit app (app/) and the library helpers it uses.

  * the seed price file and the app cache seeding;
  * every fragment mapped in app/messages.py is triggered from the library, so a reworded library message
    cannot silently bypass the mapping;
  * the library helpers added for the app (src/portfolio/), against the notebooks' golden values;
  * the app itself, run offline with streamlit.testing.v1.AppTest on a temporary copy of the seed prices.
"""
from __future__ import annotations

import shutil
import sys
import warnings
from datetime import date

import numpy as np
import pandas as pd
import pytest
import yfinance

from conftest import DEFAULT_END, DEFAULT_START, DEFAULT_TICKERS, FIXTURE, ROOT, pf

APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import inputs  # noqa: E402
import messages  # noqa: E402

SEED = ROOT / "data" / "seed_prices.csv"


def _empty_download(*args, **kwargs):
    """Stands in for yfinance.download when a ticker does not exist: nothing comes back."""
    return pd.DataFrame()


def _cache_with(tmp_path, frame, name="prices.csv"):
    path = tmp_path / name
    frame.to_csv(path)
    return path


# ======================================================================== seed prices and the app cache
def test_seed_prices_identical_to_fixture():
    seed, fixture = pd.read_csv(SEED, index_col=0), pd.read_csv(FIXTURE, index_col=0)
    pd.testing.assert_frame_equal(seed, fixture, check_exact=True)
    assert SEED.read_bytes() == FIXTURE.read_bytes()
    assert list(seed.columns) == DEFAULT_TICKERS or sorted(seed.columns) == sorted(DEFAULT_TICKERS)


def test_app_cache_seeded_from_prices_csv_if_present(tmp_path, monkeypatch):
    monkeypatch.delenv(inputs.ENV_CACHE, raising=False)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "prices.csv").write_text("from prices.csv")
    (tmp_path / "data" / "seed_prices.csv").write_text("from seed")
    path = inputs.app_cache_path(tmp_path)
    assert path == tmp_path / "data" / "app_prices.csv"
    assert path.read_text() == "from prices.csv"


def test_app_cache_seeded_from_seed_prices_otherwise(tmp_path, monkeypatch):
    monkeypatch.delenv(inputs.ENV_CACHE, raising=False)
    (tmp_path / "data").mkdir()
    shutil.copy(SEED, tmp_path / "data" / "seed_prices.csv")
    (tmp_path / "tests" / "fixtures").mkdir(parents=True)
    (tmp_path / "tests" / "fixtures" / "prices_default.csv").write_text("never used")
    path = inputs.app_cache_path(tmp_path)
    assert path.read_bytes() == SEED.read_bytes()
    path.write_text("already there")                          # an existing app cache is never re-seeded
    assert inputs.app_cache_path(tmp_path).read_text() == "already there"


def test_app_cache_env_override(tmp_path, monkeypatch):
    target = tmp_path / "elsewhere" / "cache.csv"
    monkeypatch.setenv(inputs.ENV_CACHE, str(target))
    assert inputs.app_cache_path(ROOT) == target
    assert target.read_bytes() == (ROOT / "data" / ("prices.csv" if (ROOT / "data" / "prices.csv").exists()
                                                    else "seed_prices.csv")).read_bytes()


def test_validate_request():
    ok = {"tickers": ["AAPL", "MSFT"], "start": date(2021, 1, 1), "end": date(2025, 12, 31)}
    assert inputs.validate_request(ok, today=date(2026, 1, 1)) == []
    assert len(inputs.validate_request({**ok, "tickers": ["AAPL"]}, today=date(2026, 1, 1))) == 1
    assert len(inputs.validate_request({**ok, "start": date(2026, 1, 1)}, today=date(2026, 6, 1))) == 1
    assert len(inputs.validate_request({**ok, "end": date(2026, 6, 1)}, today=date(2026, 1, 1))) == 1


# ======================================================================== every mapped message, from the library
def _raise_msg(fn):
    with pytest.raises(ValueError) as info, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fn()
    return str(info.value)


def _warn_msgs(fn, expect_error=False):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        if expect_error:
            with pytest.raises(ValueError):
                fn()
        else:
            fn()
    return [str(w.message) for w in caught]


def _error_triggers(cache_copy, moments, factor_data, tmp_path):
    mu, Sigma = moments
    F = factor_data[0]
    F_full = pf.load_ff_factors("FF5")[0]                       # the whole factor file, not just the sample dates
    B5x4 = pd.DataFrame(np.arange(1.0, 21.0).reshape(5, 4), index=F.columns, columns=list("ABCD"))
    B_dep = pd.DataFrame([[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]], index=["Mkt-RF", "HML"], columns=list("ABC"))
    B_ok = pd.DataFrame([[1.0, 0.0, 0.5], [0.0, 1.0, 0.5]], index=["Mkt-RF", "HML"], columns=list("ABC"))
    # a synthetic cache with more tickers (70) than return days (65), all of them at least 60 days
    dates = pd.read_csv(cache_copy, index_col=0, parse_dates=True).index[:66]
    rng = np.random.default_rng(0)
    wide = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (66, 70)), axis=0)), index=dates,
                        columns=[f"T{i:02d}" for i in range(70)]).rename_axis("Date")
    wide_path = _cache_with(tmp_path, wide, "wide.csv")
    # the numbers each explanation must show, computed from the data (never from the library's message)
    cache = pd.read_csv(cache_copy, index_col=0, parse_dates=True)
    short_days = len(cache.loc["2025-11-01":"2025-12-31", DEFAULT_TICKERS].dropna()) - 1   # returns = prices - 1
    minimum = pf.data.MIN_TRADING_DAYS
    wide_days, wide_tickers = len(wide) - 1, wide.shape[1]
    assert short_days < minimum and minimum <= wide_days <= wide_tickers        # each case is the one it claims
    expected = {
        "trading days of returns remain": [f"you have {short_days} trading days", f"at least {minimum} are needed"],
        "is not greater than the number of tickers": [f"you have {wide_days} trading days of returns for "
                                                      f"{wide_tickers} tickers"],
    }
    triggers = {
        "at least as many stocks": lambda: pf.minimum_norm_weights(B5x4, "HML"),
        "outside the factor data": lambda: pf.check_factor_coverage(
            "2021-01-01", (F_full.index[-1] + pd.Timedelta(days=30)).date(), F_full),
        "B B' is": lambda: pf.minimum_norm_weights(B_dep, "HML"),
        "Unknown target factor": lambda: pf.minimum_norm_weights(B_ok, "RMW"),
        "Unknown factor model": lambda: pf.load_ff_factors("FF4"),
        "is not above the GMVP's": lambda: pf.lambda_for_target_return(mu, Sigma, -1.0),
        "is below the GMVP's": lambda: pf.lambda_for_target_vol(mu, Sigma, 0.001),
        "lam must be": lambda: pf.mean_variance_weights(mu, Sigma, -1.0),
        "must be before": lambda: pf.load_returns(["AAPL", "MSFT"], "2022-01-01", "2021-01-01", cache_path=cache_copy),
        "is in the future": lambda: pf.load_returns(["AAPL", "MSFT"], "2099-01-01", "2099-12-31",
                                                    cache_path=cache_copy),
        "No tickers supplied": lambda: pf.load_returns([], DEFAULT_START, DEFAULT_END, cache_path=cache_copy),
        "At least 2 tickers with data are needed": lambda: pf.load_returns(["AAPL", "MSFT"], "2021-01-01",
                                                                           "2021-01-03", cache_path=cache_copy),
        "trading days of returns remain": lambda: pf.load_returns(DEFAULT_TICKERS, "2025-11-01", "2025-12-31",
                                                                  cache_path=cache_copy),
        "is not greater than the number of tickers": lambda: pf.load_returns(
            list(wide.columns), dates[0].date(), dates[-1].date(), cache_path=wide_path),
        "No cached prices for": lambda: pf.last_prices(["AAPL", "ZZZZ"], DEFAULT_END, cache_path=cache_copy),
        "No common cached price": lambda: pf.last_prices(["AAPL", "MSFT"], "2000-01-01", cache_path=cache_copy),
        "singular": lambda: pf.gmvp_weights(np.array([[1.0, 1.0], [1.0, 1.0]])),
    }
    return triggers, expected


def _warning_triggers(cache_copy, returns, factor_data, tmp_path):
    rf = factor_data[1]
    cache = pd.read_csv(cache_copy, index_col=0, parse_dates=True)
    late = cache.copy()
    late.iloc[0, late.columns.get_loc("MSFT")] = np.nan     # MSFT starts one day later (still covers the period)
    late_path = _cache_with(tmp_path, late, "late.csv")
    (tmp_path / "empty.csv").write_text("")
    copy2 = tmp_path / "copy2.csv"
    shutil.copy(cache_copy, copy2)
    return {
        "No price data returned for": (lambda: pf.load_returns(["AAPL", "MSFT", "ZZZZ"], DEFAULT_START, DEFAULT_END,
                                                               cache_path=copy2), False),
        "No prices for": (lambda: pf.load_returns(["AAPL", "MSFT"], "2021-01-01", "2021-01-03",
                                                  cache_path=cache_copy), True),
        "have shorter price history": (lambda: pf.load_returns(["AAPL", "MSFT"], DEFAULT_START, DEFAULT_END,
                                                               cache_path=late_path), False),
        "stock-return dates have no factor data": (lambda: pf.excess_returns(returns, rf.drop(rf.index[:3])), False),
        "ill-conditioned": (lambda: pf.gmvp_weights(np.diag([1.0, 1e-11])), False),
        "round to 0 whole shares": (lambda: pf.allocate_shares(pd.Series([0.999, 0.001], index=["AAPL", "MSFT"]),
                                                               pd.Series([200.0, 400.0], index=["AAPL", "MSFT"]),
                                                               1_000), False),
        "is unreadable": (lambda: pf.read_cache(tmp_path / "empty.csv"), False),
    }


def _check_explanation(rules, fragment, msg, explain):
    assert messages.matching_fragment(msg, rules) == fragment, (fragment, msg)
    text = dict(rules)[fragment]
    out = explain(msg)
    assert out != msg and "{" not in out
    if "{" in text:                                          # the values were extracted, not the whole message
        assert msg not in out, (fragment, out)
    return out


def test_every_error_fragment_triggered(cache_copy, moments, factor_data, tmp_path):
    triggers, expected = _error_triggers(cache_copy, moments, factor_data, tmp_path)
    assert list(triggers) == messages.ERROR_FRAGMENTS            # every mapped fragment, and nothing else
    for fragment, fn in triggers.items():
        out = _check_explanation(messages.ERROR_RULES, fragment, _raise_msg(fn), messages.explain_error)
        for piece in expected.get(fragment, []):
            assert piece in out, (fragment, piece, out)


@pytest.mark.parametrize("rules", [messages.ERROR_RULES, messages.WARNING_RULES], ids=["errors", "warnings"])
def test_fallback_to_library_message(rules):
    """A message with the fragment but not the expected shape is shown as the library's own text."""
    for fragment, text in rules:
        if "{" in text:
            assert messages._explain(rules, fragment) == fragment, fragment


def test_day_count_explanations_fall_back_when_reworded():
    reworded = ["Only a few trading days of returns remain; at least sixty are required.",
                "Too few trading days: the count is not greater than the number of tickers."]
    for msg in reworded:
        assert messages.matching_fragment(msg, messages.ERROR_RULES) is not None
        assert messages.explain_error(msg) == msg


def test_every_warning_fragment_triggered(cache_copy, returns, factor_data, tmp_path, monkeypatch):
    monkeypatch.setattr(yfinance, "download", _empty_download)
    triggers = _warning_triggers(cache_copy, returns, factor_data, tmp_path)
    assert list(triggers) == messages.WARNING_FRAGMENTS
    for fragment, (fn, expect_error) in triggers.items():
        msgs = [m for m in _warn_msgs(fn, expect_error) if fragment in m]
        assert msgs, f"no warning containing {fragment!r}"
        _check_explanation(messages.WARNING_RULES, fragment, msgs[0], messages.explain_warning)


def test_error_details_are_specific(factor_data):
    B5x4 = pd.DataFrame(np.ones((5, 4)), index=factor_data[0].columns, columns=list("ABCD"))
    out = messages.explain_error(_raise_msg(lambda: pf.minimum_norm_weights(B5x4, "HML")))
    assert "5 factors but only 4 stocks" in out and "FF3" in out
    assert messages.explain_error("something new") == "something new"   # unknown messages pass through


# ======================================================================== library helpers used by the app
def test_estimate_moments_matches_golden(returns, golden):
    mu, Sigma = pf.estimate_moments(returns)
    n = len(golden["gmvp"]["names"])
    np.testing.assert_array_equal(mu, golden["gmvp"]["mu"])
    np.testing.assert_array_equal(Sigma, np.array(golden["gmvp"]["Sigma"]).reshape(n, n))


def test_equal_weights_and_exposure():
    np.testing.assert_array_equal(pf.equal_weights(4), [0.25] * 4)
    assert pf.exposure(np.array([0.6, -0.2, 0.6])) == pytest.approx({"net": 1.0, "gross": 1.4})


def test_portfolio_returns(returns):
    w = pf.equal_weights(returns.shape[1])
    rp = pf.portfolio_returns(returns, w)
    assert rp.index.equals(returns.index)
    np.testing.assert_allclose(rp.to_numpy(), returns.mean(axis=1).to_numpy(), rtol=0, atol=1e-15)


def test_factor_inputs_matches_notebook_alignment(returns, factor_data):
    F, rf, excess = pf.factor_inputs(returns, "FF5")
    pd.testing.assert_frame_equal(F, factor_data[0])
    pd.testing.assert_series_equal(rf, factor_data[1])
    pd.testing.assert_frame_equal(excess, factor_data[2])


def test_min_norm_tracking_and_exposures_match_golden(factor_data, golden):
    g = golden["min_norm"]
    F, rf, excess = factor_data
    B, *_ = pf.estimate_loadings(excess, F, g["add_intercept"])
    w = pf.minimum_norm_weights(B, g["target"])
    np.testing.assert_array_equal(w, g["weights_target"])
    achieved = pf.achieved_exposures(B, w)
    assert list(achieved.index) == g["factors"]
    np.testing.assert_allclose(achieved.to_numpy(), pf.unit_vector(len(B), g["factors"].index(g["target"])),
                               atol=1e-12)
    t = pf.tracking_stats(pf.portfolio_returns(excess, w), F[g["target"]])
    assert t["tracking error"] == pytest.approx(g["tracking_error_in_sample"], rel=1e-12)
    assert t["correlation"] == pytest.approx(g["tracking_corr_in_sample"], rel=1e-12)


def test_last_prices(cache_copy):
    cache = pd.read_csv(cache_copy, index_col=0, parse_dates=True)
    prices, day, last = pf.last_prices(DEFAULT_TICKERS, DEFAULT_END, cache_path=cache_copy)
    assert day == last == cache.index[-1]
    pd.testing.assert_series_equal(prices, cache.loc[day, DEFAULT_TICKERS], check_names=False)
    _, day2, last2 = pf.last_prices(DEFAULT_TICKERS, "2024-06-30", cache_path=cache_copy)   # a Sunday
    assert day2 == pd.Timestamp("2024-06-28") and last2 == last


# ======================================================================== the app (AppTest, offline)
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    import streamlit as st
    cache = tmp_path / "app_prices.csv"
    shutil.copy(SEED, cache)
    monkeypatch.setenv(inputs.ENV_CACHE, str(cache))
    st.cache_data.clear()
    at = AppTest.from_file(str(APP / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    yield at
    st.cache_data.clear()


def _no_errors(at):
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def _shown_weights(at):
    df = at.tabs[0].dataframe[0].value
    return df["weight"].astype(float)


def _library_returns():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.load_returns(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=SEED)


@pytest.mark.parametrize("choice", inputs.PORTFOLIOS)
def test_app_defaults_compute(app, choice):
    app.radio(key="portfolio").set_value(choice).run()
    _no_errors(app)
    assert len(app.tabs) == 2
    assert sorted(_shown_weights(app).index) == sorted(DEFAULT_TICKERS)


def test_app_weights_equal_library(app):
    r = _library_returns()
    mu, Sigma = pf.estimate_moments(r)
    expected = {"GMVP": pf.gmvp_weights(Sigma), "Mean-variance": pf.mean_variance_weights(mu, Sigma, 5)}
    F, rf, excess = pf.factor_inputs(r, "FF5")
    B, *_ = pf.estimate_loadings(excess, F, True)
    expected["Minimum-norm"] = pf.minimum_norm_weights(B, "HML")
    for choice, w in expected.items():
        app.radio(key="portfolio").set_value(choice).run()
        _no_errors(app)
        shown = _shown_weights(app)
        lib = pd.Series(w, index=r.columns)
        np.testing.assert_array_equal(shown.loc[lib.index].to_numpy(), lib.to_numpy())


def test_app_invalid_ticker_warns(app, monkeypatch):
    monkeypatch.setattr(yfinance, "download", _empty_download)
    app.text_input(key="add_box").set_value("ZZZZ")
    app.button(key="compute").click().run()
    _no_errors(app)
    assert any("ZZZZ" in w.value for w in app.warning), [w.value for w in app.warning]
    assert "ZZZZ" not in _shown_weights(app).index


def test_app_min_norm_too_few_stocks(app):
    app.multiselect(key="ticker_select").set_value(["AAPL", "MSFT", "JPM", "XOM"])
    app.button(key="compute").click().run()
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    assert not app.exception
    assert any("at least as many stocks as factors" in e.value and "5 factors but only 4 stocks" in e.value
               for e in app.error), [e.value for e in app.error]


def test_app_end_after_factor_data(app):
    last_factor_day = pf.load_ff_factors("FF5")[0].index[-1].date()
    end = min(date.today(), date(last_factor_day.year + 1, 1, 1))
    if end <= last_factor_day:
        pytest.skip("today is not after the last factor date")
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    app.date_input(key="end_date").set_value(end)
    app.button(key="compute").click().run()
    assert not app.exception
    assert any("factor data covers" in e.value and str(last_factor_day) in e.value for e in app.error), \
        [e.value for e in app.error]


def test_app_too_short_period_shows_day_counts(app):
    seed = pd.read_csv(SEED, index_col=0, parse_dates=True)
    days = len(seed.loc["2025-11-01":"2025-12-31", DEFAULT_TICKERS].dropna()) - 1
    app.date_input(key="start_date").set_value(date(2025, 11, 1))
    app.button(key="compute").click().run()
    assert not app.exception
    assert any(f"you have {days} trading days" in e.value and f"at least {pf.data.MIN_TRADING_DAYS} are needed"
               in e.value for e in app.error), [e.value for e in app.error]


def test_app_target_return_is_achieved(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    app.radio(key="mv_mode").set_value("Target return").run()
    app.number_input(key="target_return").set_value(25.0).run()
    _no_errors(app)
    stats = app.tabs[1].dataframe[0].value
    assert stats.iloc[0]["Expected return"] == pytest.approx(0.25, rel=1e-10)
