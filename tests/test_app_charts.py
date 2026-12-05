"""The app's chart specs (palette, axes, legends, labels) and the minimum-norm run on 2023-2025 (offline, AppTest)."""
from __future__ import annotations

import json
import shutil
import sys
import warnings
from datetime import date

import numpy as np
import pytest

from conftest import DEFAULT_END, DEFAULT_START, DEFAULT_TICKERS, ROOT, pf

APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import inputs  # noqa: E402
import views  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

SEED = ROOT / "data" / "seed_prices.csv"
TABS = ["Weights", "Charts", "Data"]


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


def _seed_log_returns(start=DEFAULT_START, end=DEFAULT_END):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.load_log_returns(DEFAULT_TICKERS, start, end, cache_path=SEED)


# ======================================================================== minimum-norm on 2023-2025
def test_app_min_norm_2023_2025_runs(app):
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
