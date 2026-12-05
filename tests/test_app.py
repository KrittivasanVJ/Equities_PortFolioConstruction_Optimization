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
    F, L = factor_data[0], factor_data[2]
    F_full = pf.load_ff5()                                      # the whole factor file, not just the sample dates
    F_const = F.copy()
    F_const["HML"] = 0.001                                      # constant: collinear with the intercept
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
        "at least as many stocks": ["5 factors but only 4 stocks"],
        "trading days of returns remain": [f"you have {short_days} trading days", f"at least {minimum} are needed"],
        "is not greater than the number of tickers": [f"you have {wide_days} trading days of returns for "
                                                      f"{wide_tickers} tickers"],
    }
    triggers = {
        "at least as many stocks": lambda: pf.minimum_norm_weights(B5x4, "HML"),
        "outside the factor data": lambda: pf.check_factor_coverage(
            "2021-01-01", (F_full.index[-1] + pd.Timedelta(days=30)).date(), F_full),
        "B B' is": lambda: pf.minimum_norm_weights(B_dep, "HML"),
        "RF is the risk-free rate, not a factor": lambda: pf.minimum_norm_weights(B_ok, "RF"),
        "Unknown target factor": lambda: pf.minimum_norm_weights(B_ok, "RMW"),
        "the loadings are not identified": lambda: pf.estimate_loadings(L, F_const),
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
    L = factor_data[2]
    X = pf.load_ff5()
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
        "stock-return dates have no factor data": (lambda: pf.align_with_factors(L, X.drop(L.index[:3])), False),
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
    if messages.takes_values(text):                          # the values were extracted, not the whole message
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
        if messages.takes_values(text):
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
    assert "5 factors but only 4 stocks" in out and "Add stocks" in out and "FF3" not in out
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


def test_factor_inputs_matches_notebook_alignment(log_returns, factor_data):
    """04, step 1f: the log returns and the factor file joined on their common dates (inner join)."""
    F, rf, L = pf.factor_inputs(log_returns)
    X = pf.load_ff5()
    common = log_returns.index.intersection(X.index)
    pd.testing.assert_frame_equal(F, X.loc[common, ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]], check_freq=False)
    pd.testing.assert_series_equal(rf, X.loc[common, "RF"], check_freq=False)
    pd.testing.assert_frame_equal(L, log_returns.loc[common], check_freq=False)
    pd.testing.assert_frame_equal(F, factor_data[0]); pd.testing.assert_frame_equal(L, factor_data[2])


def test_min_norm_exposures_match_golden(factor_data, golden):
    g = golden["min_norm"]
    F, rf, L = factor_data
    B, *_ = pf.estimate_loadings(L, F)
    w = pf.minimum_norm_weights(B, g["target"])
    np.testing.assert_array_equal(w, g["weights_target"])
    achieved = pf.achieved_exposures(B, w)
    assert list(achieved.index) == g["factors"]
    np.testing.assert_allclose(achieved.to_numpy(), pf.unit_vector(len(B), g["factors"].index(g["target"])),
                               atol=1e-12)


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


def _library_min_norm(columns):
    """Notebook 04 on the seed prices: log returns, the five factors with an intercept, RF only for the cash."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        L0 = pf.load_log_returns(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=SEED)[list(columns)]
        F, rf, L = pf.factor_inputs(L0)
    B, alpha, *_ = pf.estimate_loadings(L, F)
    return F, rf, L, B, alpha


@pytest.mark.parametrize("choice", inputs.PORTFOLIOS)
def test_app_defaults_compute(app, choice):
    app.radio(key="portfolio").set_value(choice).run()
    _no_errors(app)
    assert [t.label for t in app.tabs] == ["Weights", "Charts", "Data"]                    # exactly three tabs
    assert sorted(_shown_weights(app).index) == sorted(DEFAULT_TICKERS)


def test_app_weights_equal_library(app):
    r = _library_returns()
    mu, Sigma = pf.estimate_moments(r)
    expected = {"GMVP": pf.gmvp_weights(Sigma), "Mean-variance": pf.mean_variance_weights(mu, Sigma, 5)}
    B = _library_min_norm(r.columns)[3]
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
    last_factor_day = pf.load_ff5().index[-1].date()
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


REMOVED_WIDGETS = ["mv_mode", "target_return", "target_vol", "ff_model", "target_factor", "intercept", "rf"]


def _widget_keys(at):
    return {getattr(e, "key", None) for e in _walk(at.sidebar)} - {None}


@pytest.mark.parametrize("choice", inputs.PORTFOLIOS)
def test_app_removed_widgets_are_absent(app, choice):
    """Demo simplifications: no "Choose by" / target return / target risk, no factor model, target or intercept."""
    app.radio(key="portfolio").set_value(choice).run()
    _no_errors(app)
    keys = _widget_keys(app)
    assert not keys & set(REMOVED_WIDGETS), keys & set(REMOVED_WIDGETS)
    labels = [getattr(e, "label", "") or "" for e in _walk(app.sidebar)]
    assert not any(x in lab for lab in labels for x in ("Choose by", "Target return", "Target risk", "Factor model",
                                                         "Intercept", "FF3", "Risk-free rate"))
    assert not hasattr(inputs, "MV_MODES")
    if choice == "Mean-variance":                       # only lambda remains (log-scale slider, default 5)
        assert "lam" in keys
        assert app.select_slider(key="lam").value == 5
        assert app.select_slider(key="lam").options == [str(x) for x in inputs.LAMBDA_STEPS]
    else:
        assert "lam" not in keys


def test_app_mean_variance_sidebar_has_only_the_lambda_slider(app):
    """Mean-variance adds exactly one widget to GMVP's sidebar: the lambda slider, with its label and tooltip."""
    gmvp_keys = _widget_keys(app.radio(key="portfolio").set_value("GMVP").run())
    app.radio(key="portfolio").set_value("Mean-variance").run()
    _no_errors(app)
    mv_keys = _widget_keys(app)
    assert mv_keys - gmvp_keys == {"lam"} and not gmvp_keys - mv_keys
    lam = app.select_slider(key="lam")
    assert lam.label == "Risk aversion λ (0.5 to 10,000)"
    assert lam.help == ("Steps are spaced logarithmically, because the portfolio changes much more between 0.5 and 5 "
                        "than between 5,000 and 10,000.")
    assert [x.key for x in app.sidebar.number_input] == ["capital"]           # no risk-free rate box
    assert len(app.sidebar.select_slider) == 1 and not app.sidebar.slider


def test_app_min_norm_target_is_hml(app):
    assert inputs.MN_TARGET == "HML"
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    _no_errors(app)
    assert not app.sidebar.selectbox                                    # no target dropdown
    assert any(m.value == "Target factor: **HML** (value)" for m in app.sidebar.markdown), \
        [m.value for m in app.sidebar.markdown]
    r = _library_returns()
    B = _library_min_norm(r.columns)[3]
    np.testing.assert_array_equal(_shown_weights(app).loc[r.columns].to_numpy(), pf.minimum_norm_weights(B, "HML"))


# ======================================================================== phase 3: Charts and Data tabs, note, download
import io  # noqa: E402

import pyarrow as pa  # noqa: E402

import views  # noqa: E402


def _walk(node):
    kids = getattr(node, "children", None)
    kids = kids.values() if isinstance(kids, dict) else (kids or [])
    for c in kids:
        yield c
        yield from _walk(c)


def _charts(node):
    return [e for e in _walk(node) if getattr(e, "type", "") == "vega_lite_chart"]


def _chart_frames(chart):
    """The data a rendered Altair chart draws (Streamlit sends it as Arrow datasets)."""
    return [pa.ipc.open_stream(d.data.data).read_pandas() for d in chart.proto.datasets]


def _tab(app, label):
    """Open a tab (Charts and Data are drawn only while open) and return it."""
    app.session_state["main_tab"] = label
    app.run()
    return app.tabs[TABS.index(label)]


TABS = ["Weights", "Charts", "Data"]


def test_app_heavy_tabs_are_lazy(app):
    """Charts and Data are not drawn while another tab is open; Weights always is."""
    assert app.tabs[0].dataframe
    assert not list(_walk(app.tabs[1])) and not list(_walk(app.tabs[2]))
    assert _charts(_tab(app, "Charts")) and not list(_walk(app.tabs[2]))


def _seed_moments():
    r = _library_returns()
    return (r, *pf.estimate_moments(r))


def _mv_weights(mu, Sigma, lam):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.mean_variance_weights(mu, Sigma, lam)


@pytest.mark.parametrize("choice,n_charts", [("GMVP", 3), ("Mean-variance", 2), ("Minimum-norm", 3)])
def test_app_charts_and_data_tabs_render(app, choice, n_charts):
    app.radio(key="portfolio").set_value(choice).run()
    _no_errors(app)
    assert [t.label for t in app.tabs] == ["Weights", "Charts", "Data"]
    assert len(_charts(_tab(app, "Charts"))) == n_charts
    assert len(_charts(_tab(app, "Data"))) == 1                                  # the correlation heatmap
    assert len(_tab(app, "Data").dataframe) == 1


def test_app_gmvp_risk_contributions(app):
    r, mu, Sigma = _seed_moments()
    charts = _charts(_tab(app, "Charts"))
    rc = pd.concat([f for c in charts[:2] for f in _chart_frames(c)])
    w_g = pf.gmvp_weights(Sigma)
    for pname, w in [("Equal weight", pf.equal_weights(len(mu))), ("GMVP", w_g)]:
        part = rc[rc["portfolio"] == pname]
        contrib = part[part["measure"] == "risk contribution (share of variance)"].set_index("ticker")["value"]
        weight = part[part["measure"] == "weight (share of money)"].set_index("ticker")["value"]
        assert contrib.sum() == pytest.approx(1.0, abs=1e-12)
        np.testing.assert_array_equal(contrib.loc[r.columns].to_numpy(), pf.risk_contributions(w, Sigma))
        np.testing.assert_array_equal(weight.loc[r.columns].to_numpy(), w)
    gm = rc[rc["portfolio"] == "GMVP"]
    np.testing.assert_allclose(gm[gm["measure"].str.startswith("risk")]["value"].to_numpy(),
                               gm[gm["measure"].str.startswith("weight")]["value"].to_numpy(), atol=1e-10)
    vol = pd.concat(_chart_frames(charts[2])).set_index("portfolio")["volatility"]
    pd.testing.assert_series_equal(vol, pf.volatility_comparison(r, w_g), check_names=False)


def test_app_frontier_points(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    _no_errors(app)
    r, mu, Sigma = _seed_moments()
    # layers: curve, marked portfolios and stocks, stock labels, and the chosen point (its own named dataset)
    frames = _chart_frames(_charts(_tab(app, "Charts"))[0])
    curve = next(f for f in frames if "label" not in f.columns)
    data = pd.concat([next(f for f in frames if "GMVP" in set(f.get("kind", []))),
                      next(f for f in frames if "chosen portfolio" in set(f.get("kind", [])))], ignore_index=True)
    assert set(curve["kind"]) == set(views.FRONTIER_KINDS[:2])
    # independent: sigma^2(m) = (C m^2 - 2 A m + B) / D with A, B, C, D from np.linalg.solve
    x1, xm = np.linalg.solve(Sigma, np.ones(len(mu))), np.linalg.solve(Sigma, mu)
    A, B, C = xm.sum(), mu @ xm, x1.sum()
    D = B * C - A ** 2
    m = curve["expected return"].to_numpy() / 252
    np.testing.assert_allclose(curve["volatility"].to_numpy(), np.sqrt((C * m ** 2 - 2 * A * m + B) / D * 252),
                               rtol=1e-12)
    assert len(curve) == 600
    # the chosen portfolio's point and the GMVP's are the library's annualised statistics of those weights
    chosen = data[data["kind"] == "chosen portfolio"].iloc[0]
    lib = pf.annualised_stats(_mv_weights(mu, Sigma, 5), mu, Sigma)
    assert chosen["volatility"] == lib["Volatility"]
    assert chosen["expected return"] == lib["Expected return"]
    gm = data[data["kind"] == "GMVP"].iloc[0]
    assert gm["volatility"] == pf.annualised_stats(pf.gmvp_weights(Sigma), mu, Sigma)["Volatility"]
    stocks = data[data["kind"] == "single stocks"].set_index("label")
    np.testing.assert_array_equal(stocks.loc[r.columns, "volatility"].to_numpy(),
                                  pf.asset_stats(r)["annualised volatility"].to_numpy())
    assert (data["kind"] == "tangency (max Sharpe, rf = 0)").sum() == 1    # rf = 0 is below the GMVP's return
    tan = data[data["kind"] == "tangency (max Sharpe, rf = 0)"].iloc[0]
    w_t, lam_t = pf.tangency_weights(mu, Sigma)                                  # library default rf = 0
    t = pf.annualised_stats(w_t, mu, Sigma)
    assert t["Sharpe ratio"] == pytest.approx(t["Expected return"] / t["Volatility"], rel=1e-12)
    assert tan["volatility"] == t["Volatility"] and tan["expected return"] == t["Expected return"]
    captions = " ".join(c.value for c in _tab(app, "Charts").caption)
    assert f"Tangency portfolio (max Sharpe, rf = 0): Sharpe ratio (rf = 0) {t['Sharpe ratio']:.2f}." in captions
    assert "risk-free rate of" not in captions


def test_app_weights_path_marks_chosen_lambda(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    r, mu, Sigma = _seed_moments()
    frames = _chart_frames(_charts(_tab(app, "Charts"))[1])
    path = next(f for f in frames if "ticker" in f.columns)
    lambdas = pf.lambda_grid(inputs.LAMBDA_STEPS[0], inputs.LAMBDA_STEPS[-1], 81)
    W = pf.weights_path(mu, Sigma, lambdas)
    wide = path.pivot(index="lambda", columns="ticker", values="weight").loc[lambdas, list(r.columns)]
    np.testing.assert_array_equal(wide.to_numpy(), W)
    rule = next(f for f in frames if "label" in f.columns)
    assert rule["lambda"].iloc[0] == 5 and rule["label"].iloc[0] == "chosen lambda = 5"


def test_app_lambda_change_updates_cached_charts(app):
    """The frontier and weights-path specs are cached; the chosen point and lambda marker must still follow lambda."""
    app.radio(key="portfolio").set_value("Mean-variance").run()
    r, mu, Sigma = _seed_moments()
    for lam in [20, 5, 1000]:
        app.select_slider(key="lam").set_value(lam).run()
        _no_errors(app)
        lib = pf.annualised_stats(_mv_weights(mu, Sigma, lam), mu, Sigma)
        frontier, path = _charts(_tab(app, "Charts"))
        chosen = next(f for f in _chart_frames(frontier) if "chosen portfolio" in set(f.get("kind", [])))
        assert len(chosen) == 1 and chosen["label"].iloc[0] == f"Mean-variance (lambda = {lam:.4g})"
        assert chosen["volatility"].iloc[0] == lib["Volatility"]
        assert chosen["expected return"].iloc[0] == lib["Expected return"]
        rule = next(f for f in _chart_frames(path) if "label" in f.columns)
        assert rule["lambda"].iloc[0] == lam


def test_app_min_norm_charts(app):
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    _no_errors(app)
    r = _library_returns()
    F, rf, L, B, alpha = _library_min_norm(r.columns)
    w = pf.minimum_norm_weights(B, "HML")
    heat, expo, growth = _charts(_tab(app, "Charts"))
    b = pd.concat(_chart_frames(heat)).pivot(index="factor", columns="stock", values="loading")
    np.testing.assert_array_equal(b.loc[B.index, B.columns].to_numpy(), B.to_numpy())
    e = pd.concat(_chart_frames(expo))
    ach = e[e["which"].str.startswith("achieved")].set_index("factor")["exposure"]
    np.testing.assert_array_equal(ach.loc[B.index].to_numpy(), pf.achieved_exposures(B, w).to_numpy())
    g = pd.concat(_chart_frames(growth))
    last = g.groupby("series", sort=False)["value of 1"].last()
    d = pf.intercept_decomposition(L, w, alpha)
    assert last["HML factor"] == pytest.approx(pf.growth_path(F["HML"])[-1], rel=1e-12)
    assert last["mimicking portfolio (stock positions)"] == pytest.approx(
        np.exp(d["portfolio"].sum()), rel=1e-12)                        # log returns: exp of their sum
    assert last["portfolio minus its weighted intercept"] == pytest.approx(
        pf.log_growth(d["portfolio minus intercept"])[-1], rel=1e-12)
    table = _tab(app, "Charts").dataframe[0].value
    contrib = table.set_index("stock")["w_i x alpha_i (annualised)"]
    assert contrib.index[-1] == "Total: portfolio intercept w'alpha"
    assert contrib.iloc[-1] == d["intercept (annualised)"]
    assert list(contrib.index[:-1]) == list(d["contributions (annualised)"].index)
    np.testing.assert_array_equal(contrib.iloc[:-1].to_numpy(), d["contributions (annualised)"].to_numpy())


def test_frontier_label_placement():
    """Layout helper: every stock gets a label side, and crowded stocks are not all put on the same side."""
    r, mu, Sigma = _seed_moments()
    fr = pf.efficient_frontier(mu, Sigma)
    df = views.frontier_points_frame({}, pf.asset_stats(r), fr["x_max"], fr["y_range"])
    assert set(df["placement"]) <= set(views.LABEL_SIDES) and df["placement"].notna().all()
    assert df["placement"].nunique() > 1                                   # crowded stocks were moved apart


def test_app_data_tab(app):
    r = _library_returns()
    shown = _tab(app, "Data").dataframe[0].value
    cov, start_by, end_by = pf.price_coverage(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=SEED)
    assert list(shown.index) == DEFAULT_TICKERS
    assert (shown["price days"].to_numpy() == cov["price days"].to_numpy()).all()
    np.testing.assert_array_equal(shown["annualised volatility"].to_numpy(),
                                  pf.asset_stats(r)["annualised volatility"].to_numpy())
    texts = " ".join(m.value for m in _tab(app, "Data").markdown)
    assert "no single ticker limits the common period" in texts and start_by == [] and end_by == []
    corr = pd.concat(_chart_frames(_charts(_tab(app, "Data"))[0]))
    assert len(corr) == len(DEFAULT_TICKERS) ** 2
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    texts = " ".join(m.value for m in _tab(app, "Data").markdown)
    assert "F-F_Research_Data_5_Factors_2x3_daily.csv" in texts and pf.FF5_FILE in texts
    assert str(pf.load_ff5().index[-1].date()) in texts
    assert "FF3" not in texts and "Research_Data_Factors_daily" not in texts


def test_app_short_window_note(app):
    assert not any("return days for" in i.value for i in app.info)          # default 2021-2025 range: no note
    seed = pd.read_csv(SEED, index_col=0, parse_dates=True)
    days = len(seed.loc["2025-09-01":"2025-12-31", DEFAULT_TICKERS].dropna()) - 1
    assert days < 252
    app.date_input(key="start_date").set_value(date(2025, 9, 1))
    app.button(key="compute").click().run()
    _no_errors(app)
    assert any(i.value == f"{days} return days for 8 stocks: weights estimated from short periods are noisy and "
                          f"can change a lot with the dates." for i in app.info), [i.value for i in app.info]


def test_app_download_button_and_capital_caption(app):
    buttons = [e for e in _walk(app.tabs[0]) if getattr(e, "type", "") == "download_button"]
    assert len(buttons) == 1
    assert "$100,000" in [c.value for c in app.sidebar.caption]
    alloc = next(d.value for d in app.tabs[0].dataframe if "shares" in d.value.columns)
    assert "actual weight" in alloc.columns and "weight" not in alloc.columns


def _allocation(weights, capital=100_000):
    prices, *_ = pf.last_prices(list(weights.index), DEFAULT_END, cache_path=SEED)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.allocate_shares(weights, prices, capital)


def test_results_csv_gmvp():
    r, mu, Sigma = _seed_moments()
    w = pd.Series(pf.gmvp_weights(Sigma), index=r.columns)
    positions, cash = _allocation(w)
    out = pd.read_csv(io.StringIO(views.results_csv(positions, cash)), index_col=0)
    stocks = out.drop(index=views.CASH_LABEL)
    np.testing.assert_array_equal(stocks.loc[r.columns, "target weight"].to_numpy(), w.to_numpy())
    np.testing.assert_array_equal(stocks.loc[r.columns, "shares"].to_numpy(), positions.loc[r.columns, "shares"])
    assert out.loc[views.CASH_LABEL, "value"] == cash and np.isnan(out.loc[views.CASH_LABEL, "target weight"])
    assert list(out.columns) == ["target weight", "price", "shares", "value", "actual weight"]
    assert views.results_filename("GMVP", None, date(2021, 1, 5), date(2025, 12, 31)) == \
        "gmvp_2021-01-05_2025-12-31.csv"


def test_results_csv_min_norm_has_cash_line():
    r = _library_returns()
    B = _library_min_norm(r.columns)[3]
    w = pd.Series(pf.minimum_norm_weights(B, "HML"), index=r.columns)
    table = pf.weightage_table(w.to_numpy(), list(r.columns))
    positions, cash = _allocation(w)
    csv = views.results_csv(positions, cash, table.loc[views.CASH_LABEL, "weight (% of capital)"])
    out = pd.read_csv(io.StringIO(csv), index_col=0)
    np.testing.assert_array_equal(out.loc[r.columns, "target weight"].to_numpy(), w.to_numpy())
    assert out.loc[views.CASH_LABEL, "target weight"] == table.loc[views.CASH_LABEL, "weight (% of capital)"]
    assert out.loc[views.CASH_LABEL, "value"] == cash
    assert views.results_filename("Minimum-norm", "HML", date(2021, 1, 5), date(2025, 12, 31)) == \
        "minimum-norm-HML_2021-01-05_2025-12-31.csv"


# ======================================================================== phase 3 polish
def test_zero_share_warning_text():
    prices = pd.Series([200.0, 400.0, 300.0], index=["AAPL", "MSFT", "KO"])
    one = _warn_msgs(lambda: pf.allocate_shares(pd.Series([0.999, 0.001], index=["AAPL", "MSFT"]), prices[:2],
                                                1_000))
    assert messages.explain_warning(one[0]) == ("At this capital, the target position in MSFT is smaller than one "
                                                "share, so it is not held.")
    two = _warn_msgs(lambda: pf.allocate_shares(pd.Series([0.998, 0.001, 0.001], index=prices.index), prices, 1_000))
    assert messages.explain_warning(two[0]) == ("At this capital, the target positions in MSFT and KO are each "
                                                "smaller than one share, so they are not held.")


def test_allocation_table_and_colouring():
    positions = pd.DataFrame({"target weight": [0.6, -0.2], "price": [100.0, 50.0], "shares": [600.0, -400.0],
                              "value": [60_000.0, -20_000.0], "weight": [0.6, -0.2]}, index=["AAPL", "NVDA"])
    t = views.allocation_table(positions)
    assert list(t.columns) == ["target weight", "price", "shares", "value", "actual weight"]
    assert views.allocation_styles(t.loc["AAPL"]) == [""] * 5
    styles = dict(zip(t.columns, views.allocation_styles(t.loc["NVDA"])))
    assert styles["price"] == ""
    assert all(styles[c] == views.RED for c in ["target weight", "shares", "value", "actual weight"])


def test_money_format():
    assert views.money(100_000) == "$100,000"
    assert views.money(27_317.41) == "$27,317.41"
    assert views.money(-44_097.31, cents=True) == "-$44,097.31"
    assert views.money(37_034.4, signed=True, cents=False) == "+$37,034"
    assert views.money(316.1, cents=True) == "$316.10"
    assert views.money(-0.001, cents=True) == "$0.00"
