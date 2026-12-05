"""Library functions added for the app's Backtest tab (phase 4), against notebook 05's golden values."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pytest

from conftest import pf

LABEL = {"gmvp": "GMVP", "mv": "Mean-variance (lambda = 5)", "mn": "Minimum-norm (HML)", "ew": "Equal weight",
         "factor": "HML factor"}
COLUMNS = {"ann. return (arith.)": "ann. return (arith.)", "volatility": "volatility", "Sharpe": "Sharpe (RF = 0)",
           "max drawdown": "max drawdown", "avg turnover": "avg turnover", "avg gross exposure": "avg gross exposure"}


@pytest.fixture(scope="module")
def gold(golden):
    return golden["backtest"]


@pytest.fixture(scope="module")
def runs(returns, log_returns, gold):
    s = gold["settings"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return {"gmvp": pf.stock_backtest(returns, "gmvp", s["TRAIN_DAYS"], s["HOLD_DAYS"]),
                "mv": pf.stock_backtest(returns, "mv", s["TRAIN_DAYS"], s["HOLD_DAYS"], s["LAM"]),
                "mn": pf.min_norm_backtest(log_returns, s["TRAIN_DAYS"], s["HOLD_DAYS"], s["TARGET_FACTOR"],
                                           s["COST_BPS"])}


# ======================================================================== stock-only backtest (no factor data)
def test_stock_backtest_equals_full_engine(returns, factor_data, gold):
    F, rf, L = factor_data
    s = gold["settings"]
    assert returns.index.equals(L.index)                      # on the defaults the factor-aligned dates are the same
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        full = pf.rolling_backtest(returns, L, F, rf, s["TRAIN_DAYS"], s["HOLD_DAYS"], s["LAM"], s["TARGET_FACTOR"])
        for method in ("gmvp", "mv"):
            alone = pf.stock_backtest(returns, method, s["TRAIN_DAYS"], s["HOLD_DAYS"], s["LAM"])
            assert list(alone["net"].columns) == [method, "ew"]
            for col in (method, "ew"):
                np.testing.assert_array_equal(alone["net"][col].to_numpy(), full["net"][col].to_numpy())
            np.testing.assert_array_equal(alone["turnover"][method].to_numpy(), full["turnover"][method].to_numpy())


def test_stock_backtest_needs_no_factor_data(returns):
    """Dates after the factor data (which ends 2026-08-31) still work for GMVP and mean-variance."""
    late = returns.copy()
    late.index = pd.bdate_range("2027-01-04", periods=len(late))
    assert late.index[0] > pf.load_ff5().index[-1]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bt = pf.stock_backtest(late, "gmvp", 252, 21)
    np.testing.assert_array_equal(bt["net"]["gmvp"].to_numpy(),
                                  pf.stock_backtest(returns, "gmvp", 252, 21)["net"]["gmvp"].to_numpy())
    with pytest.raises(ValueError, match="stock_backtest runs"):
        pf.stock_backtest(returns, "mn", 252, 21)


def test_min_norm_backtest_inputs(log_returns, factor_data):
    L, F, rf = pf.min_norm_backtest_inputs(log_returns)
    pd.testing.assert_frame_equal(L, factor_data[2])
    pd.testing.assert_frame_equal(F, factor_data[0])
    pd.testing.assert_series_equal(rf, factor_data[1])
    assert L.index.equals(F.index) and list(F.columns) == pf.FACTOR_NAMES and "RF" not in F.columns


# ======================================================================== summary (05 B1)
@pytest.mark.parametrize("method", ["gmvp", "mv", "mn"])
def test_backtest_summary_matches_golden(runs, gold, method):
    summary = pf.backtest_summary(runs[method], method)
    assert list(summary) == [method, pf.BENCHMARK[method]]
    for key, row in summary.items():
        g = gold["summary"][LABEL[key]]
        for mine, theirs in COLUMNS.items():
            if isinstance(g[theirs], float) and np.isnan(g[theirs]):
                assert np.isnan(row[mine]), (key, mine)
            else:
                assert row[mine] == g[theirs], (key, mine, row[mine], g[theirs])
        assert (f"{row['geometric return']:+.2%}" if not row["ruined"] else "ruined") == g["geometric return"]


def test_backtest_summary_rf(runs):
    s0, s5 = pf.backtest_summary(runs["gmvp"], "gmvp"), pf.backtest_summary(runs["gmvp"], "gmvp", rf=0.05)
    assert s5["gmvp"]["Sharpe"] < s0["gmvp"]["Sharpe"] and s5["gmvp"]["volatility"] == s0["gmvp"]["volatility"]
    m0, m5 = pf.backtest_summary(runs["mn"], "mn"), pf.backtest_summary(runs["mn"], "mn", rf=0.05)
    assert m5["mn"]["Sharpe"] < m0["mn"]["Sharpe"]            # minimum-norm is a total return (cash at RF), like GMVP
    assert m5["factor"]["Sharpe"] == m0["factor"]["Sharpe"]  # the factor is an excess return: rf not subtracted again


def test_in_sample_summary_matches_risk_tab(returns, moments):
    mu, Sigma = moments
    w = pf.gmvp_weights(Sigma)
    row = pf.in_sample_summary(returns, w)
    stats = pf.annualised_stats(w, mu, Sigma)
    assert row["ann. return (arith.)"] == pytest.approx(stats["Expected return"], rel=1e-12)
    assert row["volatility"] == pytest.approx(stats["Volatility"], rel=1e-12)
    assert row["avg gross exposure"] == pytest.approx(pf.exposure(w)["gross"]) and np.isnan(row["avg turnover"])


# ======================================================================== growth and drawdown (05 A9)
def test_growth_drawdown(runs, gold):
    for method in ("gmvp", "mv", "mn"):
        for key in (method, pf.BENCHMARK[method]):
            g, dd, ruin = pf.growth_drawdown(runs[method]["net"][key])
            assert g[-1] == gold["final_value_of_1"][key] and ruin is None
            assert dd.min() == gold["summary"][LABEL[key]]["max drawdown"]
    g, dd, ruin = pf.growth_drawdown([0.1, -0.5, -1.2, 0.3])
    assert ruin == 2 and g[2] == 0 and np.isnan(g[3]) and dd[3] == -1.0


# ======================================================================== predicted vs realised (05 A4, A5)
def test_predicted_vs_realised_matches_golden(runs, gold):
    gm = pf.predicted_vs_realised(runs["gmvp"], "gmvp")
    assert [str(d.date()) for d in gm.index] == gold["test_starts"]
    np.testing.assert_array_equal(gm["predicted volatility"].to_numpy(), gold["gmvp_predicted_vol"])
    np.testing.assert_array_equal(gm["realised volatility"].to_numpy(), gold["gmvp_realised_vol"])
    mv = pf.predicted_vs_realised(runs["mv"], "mv")
    for col, key in [("predicted return", "mv_predicted_return"), ("realised return", "mv_realised_return"),
                     ("predicted volatility", "mv_predicted_vol"), ("realised volatility", "mv_realised_vol")]:
        np.testing.assert_array_equal(mv[col].to_numpy(), gold[key])


# ======================================================================== tracking and attribution (05 A6)
def test_tracking_attribution_matches_golden(runs, gold):
    t = pf.tracking_attribution(runs["mn"])
    assert t["tracking error"] == gold["tracking_error"] and t["correlation"] == gold["tracking_corr"]
    assert t["tracking error (in-sample)"] == gold["tracking_error_in_sample"]
    assert t["correlation (in-sample)"] == gold["tracking_corr_in_sample"]
    assert t["realised exposures"].to_dict() == gold["realised_exposures"]
    assert t["portfolio return"] == gold["return_portfolio"] and t["factor return"] == gold["return_factor"]
    assert t["factor part"].to_dict() == gold["factor_part"]
    assert list(t["stock-specific part"].index) == list(gold["stock_specific_part"])
    assert t["stock-specific part"].to_dict() == gold["stock_specific_part"]
    assert t["cash part"] == gold["cash_part"]
    assert (t["factor part total"] + t["stock-specific total"] + t["cash part"]
            == pytest.approx(t["portfolio return"], rel=1e-10))
    assert t["gap"] == t["portfolio return"] - t["factor return"]


def test_min_norm_backtest_too_few_stocks(returns):
    with pytest.raises(ValueError, match="5 factors but only 4 stocks"):
        pf.min_norm_backtest(np.log1p(returns.iloc[:, :4]), 252, 21, "HML")
