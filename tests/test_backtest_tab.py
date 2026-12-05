"""Phase 4: the app's Backtest tab, the backtest error messages and the cosmetic chart fixes (offline, AppTest)."""
from __future__ import annotations

import json
import shutil
import sys
import warnings
from datetime import date

import numpy as np
import pandas as pd
import pytest

from conftest import DEFAULT_END, DEFAULT_START, DEFAULT_TICKERS, ROOT, pf

APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import inputs  # noqa: E402
import messages  # noqa: E402
import views  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

SEED = ROOT / "data" / "seed_prices.csv"
TABS = ["Weights", "Risk and return", "Charts", "Data", "Backtest"]
LABEL = {"gmvp": "GMVP", "mv": "Mean-variance (lambda = 5)", "mn": "Minimum-norm (HML)", "ew": "Equal weight",
         "factor": "HML factor"}
METHOD = {"GMVP": "gmvp", "Mean-variance": "mv", "Minimum-norm": "mn"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    import streamlit as st
    cache = tmp_path / "app_prices.csv"
    shutil.copy(SEED, cache)
    monkeypatch.setenv(inputs.ENV_CACHE, str(cache))
    st.cache_data.clear()
    at = AppTest.from_file(str(APP / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    yield at
    st.cache_data.clear()


def _tab(app, label):
    app.session_state["main_tab"] = label
    app.run()
    return app.tabs[TABS.index(label)]


def _no_errors(app):
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]


def _walk(node):
    kids = getattr(node, "children", None)
    kids = kids.values() if isinstance(kids, dict) else (kids or [])
    for c in kids:
        yield c
        yield from _walk(c)


def _charts(node):
    return [e for e in _walk(node) if getattr(e, "type", "") == "vega_lite_chart"]


def _spec(chart):
    return json.loads(chart.proto.spec)


def _layers(spec):
    """All (nested) layer specs of a Vega-Lite spec."""
    for layer in spec.get("layer", []):
        yield layer
        yield from _layers(layer)


def _run_backtest(app, choice):
    app.radio(key="portfolio").set_value(choice).run()
    _tab(app, "Backtest")
    app.button(key="bt_run").click().run()
    return app.tabs[TABS.index("Backtest")]


def _seed_returns():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.load_returns(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=SEED)


def _seed_log_returns(start=DEFAULT_START, end=DEFAULT_END):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.load_log_returns(DEFAULT_TICKERS, start, end, cache_path=SEED)


# ======================================================================== the Backtest tab
def test_backtest_waits_for_the_button(app):
    tab = _tab(app, "Backtest")
    _no_errors(app)
    assert not tab.dataframe and any("press Run backtest" in i.value for i in tab.info)


@pytest.mark.parametrize("choice", ["GMVP", "Mean-variance", "Minimum-norm"])
def test_backtest_summary_equals_library_and_golden(app, golden, choice):
    tab = _run_backtest(app, choice)
    _no_errors(app)
    shown = tab.dataframe[0].value
    method = METHOD[choice]
    r = _seed_returns()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = (pf.min_norm_backtest(_seed_log_returns()[list(r.columns)], 252, 21, "HML") if method == "mn" else
              pf.stock_backtest(r, method, 252, 21, 5.0))
    lib = pf.backtest_summary(bt, method)
    g = golden["backtest"]["summary"]
    for i, key in enumerate((method, pf.BENCHMARK[method])):
        row = shown.iloc[i]
        assert shown.index[i] == f"{LABEL[key]} (out-of-sample)"
        assert row["ann. return (arith.)"] == lib[key]["ann. return (arith.)"] == g[LABEL[key]]["ann. return (arith.)"]
        assert row["volatility"] == lib[key]["volatility"] == g[LABEL[key]]["volatility"]
        sharpe = [c for c in shown.columns if c.startswith("Sharpe")][0]
        assert row[sharpe] == lib[key]["Sharpe"] == g[LABEL[key]]["Sharpe (RF = 0)"]
        assert row["max drawdown"] == lib[key]["max drawdown"] == g[LABEL[key]]["max drawdown"]
        assert row["avg turnover"] == lib[key]["avg turnover"] == g[LABEL[key]]["avg turnover"]
    assert "in-sample" in shown.index[2]
    # the growth chart is drawn from the library's growth_drawdown (final values as in 05)
    from test_app import _chart_frames
    charts = _charts(tab)
    assert len(charts) >= 3
    growth = next(f for f in _chart_frames(charts[0]) if "value of 1" in f.columns and len(f) > 2)
    last = growth.groupby("series", sort=False)["value of 1"].last()
    for key in (method, pf.BENCHMARK[method]):
        assert last[LABEL[key]] == pf.growth_drawdown(bt["net"][key])[0][-1] == \
            golden["backtest"]["final_value_of_1"][key]
    texts = " ".join(m.value for m in tab.markdown)
    assert "past data only" in texts and "shorting is free" in texts and "Hindsight" in texts


def test_backtest_in_sample_row_matches_risk_tab(app):
    tab = _run_backtest(app, "GMVP")
    shown = tab.dataframe[0].value.iloc[2]
    risk = app.tabs[1].dataframe[0].value.loc["GMVP"]
    assert shown["ann. return (arith.)"] == pytest.approx(risk["Expected return"], rel=1e-12)
    assert shown["volatility"] == pytest.approx(risk["Volatility"], rel=1e-12)


def test_backtest_detail_gmvp_and_min_norm(app, golden):
    g = golden["backtest"]
    tab = _run_backtest(app, "GMVP")
    from test_app import _chart_frames
    frames = [f for c in _charts(tab) for f in _chart_frames(c)]
    pr = next(f for f in frames if "predicted volatility" in f.columns and "test start" in f.columns)
    np.testing.assert_array_equal(pr["predicted volatility"].to_numpy(), g["gmvp_predicted_vol"])
    tab = _run_backtest(app, "Minimum-norm")
    _no_errors(app)
    tracking = tab.dataframe[1].value
    assert tracking.iloc[0, 0] == g["tracking_error"] and tracking.iloc[0, 1] == g["tracking_error_in_sample"]
    assert tracking.iloc[1, 0] == g["tracking_corr"] and tracking.iloc[1, 1] == g["tracking_corr_in_sample"]
    factor_part = tab.dataframe[2].value.set_index("factor").iloc[:, 0]
    assert factor_part.drop("Total factor part").to_dict() == g["factor_part"]
    texts = " ".join(m.value for m in tab.markdown)                   # the three parts add up to the total return
    assert f"cash part (remainder at RF) {g['cash_part']:+.2%}" in texts
    assert f"portfolio return {g['return_portfolio']:+.2%}" in texts and "total return" in texts


def test_backtest_stale_settings(app):
    _run_backtest(app, "GMVP")
    app.number_input(key="bt_hold").set_value(42)          # changed in the form but not run
    app.button(key="bt_run").click().run()
    assert app.tabs[4].dataframe                           # the new settings ran
    app.radio(key="portfolio").set_value("Mean-variance").run()
    assert any("changed since the last run" in i.value for i in app.tabs[4].info)


def test_backtest_gmvp_and_mv_never_load_factor_data(app, monkeypatch):
    def no_factors(*a, **k):
        raise AssertionError("factor data loaded for a GMVP / mean-variance backtest")
    monkeypatch.setattr(pf.backtest, "load_ff5", no_factors)
    monkeypatch.setattr(pf.backtest, "align_with_factors", no_factors)
    for choice in ("GMVP", "Mean-variance"):
        tab = _run_backtest(app, choice)
        _no_errors(app)
        assert tab.dataframe


def test_backtest_too_short_shows_numbers(app):
    seed = pd.read_csv(SEED, index_col=0, parse_dates=True)
    days = len(seed.loc["2025-03-01":DEFAULT_END, DEFAULT_TICKERS].dropna()) - 1
    assert 60 <= days <= 252
    app.date_input(key="start_date").set_value(date(2025, 3, 1))
    app.button(key="compute").click().run()
    tab = _run_backtest(app, "GMVP")
    assert not app.exception
    assert any(f"you have {days} return days and a training window of 252 days" in e.value for e in tab.error), \
        [e.value for e in tab.error]


def test_too_few_stocks_message_shows_numbers(log_returns):
    with pytest.raises(ValueError) as info:
        pf.min_norm_backtest(log_returns.iloc[:, :4], 252, 21, "HML")
    assert "5 factors but only 4 stocks have data" in messages.explain_error(info.value)


def test_app_min_norm_2023_2025_runs_and_backtests(app):
    """2023 to 2025 (RF constant within 2023, 2024 and 2025): the five-factor regression without RF works."""
    app.date_input(key="start_date").set_value(date(2023, 1, 1))
    app.button(key="compute").click().run()
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    _no_errors(app)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cols = list(pf.load_returns(DEFAULT_TICKERS, "2023-01-01", DEFAULT_END, cache_path=SEED).columns)
    L = _seed_log_returns("2023-01-01", DEFAULT_END)[cols]                # the app's column order
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        F, rf, L_ = pf.factor_inputs(L)
    B, *_ = pf.estimate_loadings(L_, F)
    shown = app.tabs[0].dataframe[0].value["weight"].astype(float)
    np.testing.assert_array_equal(shown.loc[B.columns].to_numpy(), pf.minimum_norm_weights(B, "HML"))
    tab = _run_backtest(app, "Minimum-norm")
    _no_errors(app)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = pf.min_norm_backtest(L[list(B.columns)], 252, 21, "HML")
    assert tab.dataframe[0].value.iloc[0]["ann. return (arith.)"] == pf.backtest_summary(bt, "mn")["mn"][
        "ann. return (arith.)"]


# ======================================================================== backtest error fragments, from the library
def _backtest_triggers(returns):
    return {
        "No test days": lambda: pf.stock_backtest(returns.iloc[:300], "gmvp", 300, 21),
        "is below MIN_TRADING_DAYS": lambda: pf.stock_backtest(returns, "gmvp", 30, 21),
        "hold_days must be at least 1": lambda: pf.stock_backtest(returns, "gmvp", 252, 0),
        "Training window has": lambda: pf.window_weights(returns.iloc[:5], returns.iloc[:5],
                                                         pd.DataFrame(index=returns.index[:5]), 1.0, None),
    }


def test_every_backtest_fragment_triggered(returns):
    triggers = _backtest_triggers(returns)
    assert list(triggers) == messages.BACKTEST_ERROR_FRAGMENTS
    expected = {"No test days": ["you have 300 return days and a training window of 300 days"],
                "is below MIN_TRADING_DAYS": [f"at least {pf.MIN_TRADING_DAYS} days; you chose 30"],
                "Training window has": [f"5 days for {returns.shape[1]} stocks", f"at least {pf.MIN_TRADING_DAYS} days"]}
    for fragment, fn in triggers.items():
        with pytest.raises(ValueError) as info, warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fn()
        msg = str(info.value)
        assert messages.matching_fragment(msg, messages.BACKTEST_ERROR_RULES) == fragment
        assert messages.matching_fragment(msg, messages.ERROR_RULES) is None      # no overlap with phase 2 rules
        out = messages.explain_error(msg)
        assert out != msg and "{" not in out
        for piece in expected.get(fragment, []):
            assert piece in out, (fragment, out)
        if messages.takes_values(dict(messages.BACKTEST_ERROR_RULES)[fragment]):
            assert messages._explain(messages.BACKTEST_ERROR_RULES, fragment) == fragment   # fallback


# ======================================================================== cosmetic fixes, from the chart specs
def test_palette_same_ticker_same_colour(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    frontier, path = _charts(_tab(app, "Charts"))
    expected = views.ticker_colors(DEFAULT_TICKERS)
    assert len(set(expected.values())) == len(DEFAULT_TICKERS)           # distinct hues for up to 10 tickers
    maps = []
    for spec in (_spec(frontier), _spec(path)):
        for layer in _layers(spec):
            color = layer.get("encoding", {}).get("color", {})
            if color.get("field") in ("label", "ticker"):
                maps.append(dict(zip(color["scale"]["domain"], color["scale"]["range"])))
    assert len(maps) >= 3 and all(m == expected for m in maps)


def test_weights_path_axis_starts_at_slider_minimum(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    path = _spec(_charts(_tab(app, "Charts"))[1])
    x = next(layer["encoding"]["x"] for layer in _layers(path) if layer.get("encoding", {}).get("color", {})
             .get("field") == "ticker")
    assert x["scale"]["domain"] == [inputs.LAMBDA_STEPS[0], inputs.LAMBDA_STEPS[-1]] and x["scale"]["nice"] is False


def test_frontier_legend_symbols(app):
    app.radio(key="portfolio").set_value("Mean-variance").run()
    spec = _spec(_charts(_tab(app, "Charts"))[0])
    assert spec["resolve"]["scale"] == {"color": "independent", "shape": "independent", "strokeDash": "independent"}
    layers = list(_layers(spec))
    line = next(l for l in layers if (l.get("mark") or {}).get("type") == "line")
    assert line["encoding"]["strokeDash"]["scale"]["range"] == [[1, 0], [6, 4]]          # solid, dashed
    assert line["encoding"]["strokeDash"].get("legend") is not None
    chosen = next(l for l in layers if l.get("data", {}).get("name") == "chosen")
    assert chosen["mark"]["filled"] is False and chosen["mark"]["shape"] == "circle"     # hollow ring


def test_exposure_bars_are_labelled(app):
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    spec = _spec(_charts(_tab(app, "Charts"))[1])
    text = next(l for l in _layers(spec) if (l.get("mark") or {}).get("type") == "text")
    assert text["encoding"]["text"]["field"] == "shown" and text["encoding"]["text"]["format"] == "+.2f"
    assert any("abs(datum.exposure) < 0.005" in t.get("calculate", "") for t in text.get("transform", []))


def test_weight_axis_has_zero_tick(app):
    spec = _spec(_charts(app.tabs[0])[0])
    bars = next(l for l in _layers(spec) if (l.get("mark") or {}).get("type") == "bar")
    values = bars["encoding"]["x"]["axis"]["values"]
    assert 0 in values and values == sorted(values)
    assert views.weight_ticks([-0.44, 0.37]) == [-0.6, -0.4, -0.2, 0.0, 0.2, 0.4]     # 0.1 steps: too many ticks
    assert 0.0 in views.weight_ticks([0.1, 0.3]) and 0.0 in views.weight_ticks([-2.0, -0.5])
