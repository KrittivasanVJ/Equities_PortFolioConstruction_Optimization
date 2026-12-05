"""Notebook 04's minimum-norm conventions, as used by the library and the app.

Log returns (first day dropped), regressed with an intercept on the five FF5 factors in decimals; RF is not a
regressor and is used only for the cash remainder, (1 - sum(w)) RF. FF3, the factor-model choice and the intercept
option are gone.
"""
from __future__ import annotations

import inspect
import warnings

import numpy as np
import pandas as pd
import pytest

from conftest import DEFAULT_END, DEFAULT_TICKERS, ROOT, pf
from test_app import _charts, _chart_frames, _no_errors, _tab, app  # noqa: F401  (app is a fixture)

FIVE = ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]
APP_SOURCES = sorted((ROOT / "app").glob("*.py"))
LIB_SOURCES = sorted((ROOT / "src" / "portfolio").glob("*.py"))


def _text(paths):
    return "\n".join(p.read_text(encoding="utf-8") for p in paths)


# ======================================================================== FF3 and the model choice are gone
def test_ff3_is_gone():
    for name in ("load_ff_factors", "FF_FILES", "excess_returns"):
        assert not hasattr(pf, name) and name not in getattr(pf, "__all__", []), name
    for text in (_text(LIB_SOURCES), _text(APP_SOURCES)):
        assert "FF3" not in text and "F-F_Research_Data_Factors_daily" not in text
    assert pf.FF5_FILE == "F-F_Research_Data_5_Factors_2x3_daily.csv"


# ======================================================================== the intercept option is gone
@pytest.mark.parametrize("fn", ["factor_inputs", "window_weights", "rolling_backtest", "min_norm_backtest",
                                "min_norm_backtest_inputs"])
def test_no_intercept_or_model_argument(fn):
    params = inspect.signature(getattr(pf, fn)).parameters
    assert "add_intercept" not in params and "model" not in params, (fn, list(params))


def test_app_has_no_intercept_or_model_option():
    text = _text(APP_SOURCES)
    for piece in ("add_intercept", 'key="intercept"', 'key="ff_model"', 'key="target_factor"', 'settings["model"]',
                  'settings["intercept"]'):
        assert piece not in text, piece


# ======================================================================== RF is never a regressor
def test_rf_is_never_a_regressor(factor_data, returns, monkeypatch):
    F, rf, L = factor_data
    assert list(F.columns) == FIVE and rf.name == "RF"
    B, alpha, r2, E = pf.estimate_loadings(L, F)
    assert list(B.index) == FIVE
    seen = []
    original = pf.backtest.estimate_loadings

    def spy(returns_, factors_, *args, **kwargs):
        seen.append(list(factors_.columns))
        assert not args and not kwargs                         # always the default: an intercept
        return original(returns_, factors_)
    monkeypatch.setattr(pf.backtest, "estimate_loadings", spy)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = pf.min_norm_backtest(L, 252, 21, "HML")
    assert seen and all(cols == FIVE for cols in seen)
    assert all(list(r["B"].index) == FIVE for r in bt["records"])
    with pytest.raises(ValueError, match="RF is the risk-free rate, not a factor"):
        pf.minimum_norm_weights(B, "RF")


def test_app_loadings_have_five_rows(app):  # noqa: F811
    app.radio(key="portfolio").set_value("Minimum-norm").run()
    _no_errors(app)
    heat = _charts(_tab(app, "Charts"))[0]
    rows = set(pd.concat(_chart_frames(heat))["factor"])
    assert rows == set(FIVE)


# ======================================================================== log returns, first day dropped
def test_log_returns_first_day_dropped(cache_copy, log_returns, returns):
    prices = pd.read_csv(cache_copy, index_col=0, parse_dates=True)[list(log_returns.columns)]
    prices = prices.loc[:DEFAULT_END]
    expected = np.log(prices / prices.shift(1)).dropna()                     # notebook 04, step 1f
    pd.testing.assert_frame_equal(log_returns, expected.loc[log_returns.index], check_freq=False)
    assert log_returns.index.equals(returns.index)                           # same dates as the simple returns
    assert log_returns.index[0] > prices.index[0]                            # the first day has no return
    np.testing.assert_allclose(log_returns.to_numpy(), np.log1p(returns[list(log_returns.columns)].to_numpy()),
                               rtol=0, atol=1e-15)


# ======================================================================== the cash remainder in the backtest return
def test_backtest_return_includes_cash_at_rf(factor_data):
    F, rf, L = factor_data
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = pf.min_norm_backtest(L, 252, 21, "HML")
    off = bt["records"][0]["s"]
    for rec in bt["records"][:3] + bt["records"][-2:]:
        w = rec["weights"]["mn"]
        s, e = rec["s"], rec["e"]
        expected = L.iloc[s:e].to_numpy() @ w + (1.0 - w.sum()) * rf.iloc[s:e].to_numpy()
        np.testing.assert_array_equal(bt["gross"]["mn"].to_numpy()[s - off:e - off], expected)
    assert abs(1.0 - bt["records"][0]["weights"]["mn"].sum()) > 0.01       # the cash term is not trivially zero


# ======================================================================== 2023 to 2025: RF constant within each year
def test_min_norm_2023_2025_runs(cache_copy):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        L0 = pf.load_log_returns(DEFAULT_TICKERS, "2023-01-01", DEFAULT_END, cache_path=cache_copy)
        F, rf, L = pf.factor_inputs(L0)
    for year in (2023, 2024, 2025):
        assert rf.loc[str(year)].nunique() == 1                       # why RF could not be a regressor here
    X = pf.load_ff5().loc[L.index]
    with pytest.raises(ValueError, match="the loadings are not identified"):
        pf.estimate_loadings(L.loc["2023"], X.loc["2023"])           # with RF as a sixth regressor
    B, *_ = pf.estimate_loadings(L, F)
    for k, factor in enumerate(FIVE):
        np.testing.assert_allclose(B.to_numpy() @ pf.minimum_norm_weights(B, factor), pf.unit_vector(5, k),
                                   rtol=0, atol=1e-10)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = pf.min_norm_backtest(L0, 252, 21, "HML")
    assert np.isfinite(bt["net"]["mn"]).all() and len(bt["records"]) >= 20
    t = pf.tracking_attribution(bt)
    assert t["factor part total"] + t["stock-specific total"] + t["cash part"] == pytest.approx(t["portfolio return"],
                                                                                              rel=1e-10)
