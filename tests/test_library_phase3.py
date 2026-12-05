"""Library functions added for the app's Charts and Data tabs (phase 3), against the notebooks' golden values.

Each function is compared with the value its notebook computes (tests/golden/, exported by
scripts/export_golden.py), and where possible also with an independent calculation.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pytest

from conftest import DEFAULT_END, DEFAULT_START, DEFAULT_TICKERS, pf


# ======================================================================== price coverage (before alignment)
def test_price_coverage_default(cache_copy):
    cache = pd.read_csv(cache_copy, index_col=0, parse_dates=True).loc[DEFAULT_START:DEFAULT_END, DEFAULT_TICKERS]
    table, start_by, end_by = pf.price_coverage(DEFAULT_TICKERS, DEFAULT_START, DEFAULT_END, cache_path=cache_copy)
    assert list(table.index) == DEFAULT_TICKERS
    for t in DEFAULT_TICKERS:                                  # independent: the column's own non-missing prices
        s = cache[t].dropna()
        assert table.loc[t, "first price"] == s.index[0] and table.loc[t, "last price"] == s.index[-1]
        assert table.loc[t, "price days"] == len(s)
    assert start_by == [] and end_by == []                     # all eight span the whole period


def test_price_coverage_names_the_limiting_tickers(cache_copy, tmp_path):
    cache = pd.read_csv(cache_copy, index_col=0, parse_dates=True)
    late = cache.copy()
    late.iloc[:1, late.columns.get_loc("MSFT")] = np.nan       # MSFT starts 1 trading day later
    late.iloc[-2:, late.columns.get_loc("KO")] = np.nan        # KO ends 2 trading days earlier (both inside the cache tolerance)
    path = tmp_path / "late.csv"
    late.to_csv(path)
    table, start_by, end_by = pf.price_coverage(["AAPL", "MSFT", "KO"], DEFAULT_START, DEFAULT_END, cache_path=path)
    assert start_by == ["MSFT"] and end_by == ["KO"]
    assert table.loc["MSFT", "first price"] == cache.index[1] and table.loc["KO", "last price"] == cache.index[-3]
    assert table.loc["MSFT", "price days"] == len(cache) - 1 and table.loc["AAPL", "price days"] == len(cache)
    # consistent with load_returns: the aligned returns start the day after MSFT's first price
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = pf.load_returns(["AAPL", "MSFT", "KO"], DEFAULT_START, DEFAULT_END, cache_path=path)
    assert r.index[0] == cache.index[2] and r.index[-1] == cache.index[-3]
    assert any("['MSFT'] have shorter price history" in str(w.message) for w in caught)


def test_price_coverage_unknown_ticker(cache_copy):
    with pytest.raises(ValueError, match="No cached prices for"):
        pf.price_coverage(["AAPL", "ZZZZ"], DEFAULT_START, DEFAULT_END, cache_path=cache_copy)


# ======================================================================== per-stock statistics and correlation
def test_asset_stats_matches_golden(returns, golden):
    s = pf.asset_stats(returns)
    assert list(s.index) == golden["gmvp"]["names"]
    np.testing.assert_array_equal(s["annualised mean return"].to_numpy(), np.array(golden["gmvp"]["mu"]) * 252)
    np.testing.assert_array_equal(s["annualised volatility"].to_numpy(), golden["gmvp"]["vol_ann"])


def test_correlation_matrix_matches_golden(returns, golden):
    n = returns.shape[1]
    R = pf.correlation_matrix(returns)
    np.testing.assert_array_equal(R.to_numpy(), np.array(golden["gmvp"]["correlation"]).reshape(n, n))
    assert list(R.index) == list(R.columns) == list(returns.columns)


# ======================================================================== GMVP volatility comparison (02 A12)
def test_volatility_comparison_matches_golden(returns, golden):
    gold = golden["gmvp"]["volatility_comparison"]
    exact = pf.volatility_comparison(returns, np.array(golden["gmvp"]["weights"]))       # 02's official weights
    assert list(exact.index) == list(gold) and list(exact.to_numpy()) == list(gold.values())
    lib = pf.volatility_comparison(returns, pf.gmvp_weights(returns.cov().to_numpy()))   # the app's weights
    np.testing.assert_allclose(lib.to_numpy(), list(gold.values()), rtol=1e-13)
    assert exact.iloc[2] <= exact.iloc[0] and exact.iloc[2] <= exact.iloc[1]             # GMVP is the calmest


# ======================================================================== efficient frontier and weights path (03)
def test_efficient_frontier_matches_golden(moments, golden):
    mu, Sigma = moments
    g = golden["mv"]
    fr = pf.efficient_frontier(mu, Sigma)
    assert fr["x_max"] == pytest.approx(g["x_max"], rel=1e-15)
    for branch in ("upper", "lower"):
        for col in ("volatility", "expected return"):
            np.testing.assert_allclose(fr[branch][col].to_numpy(), g[f"frontier_{branch}"][col], rtol=1e-13)
    y_lo = min(g["m_lo"], min(mu), 0) * 252 * 1.05 - 0.02                 # 03 A6's frame, from the golden values
    y_hi = max(g["m_hi"], max(mu)) * 252 * 1.05
    assert fr["y_range"] == pytest.approx((y_lo, y_hi), rel=1e-13)
    vol_g, ret_g = fr["gmvp"]
    stats = pf.annualised_stats(pf.gmvp_weights(Sigma), mu, Sigma)
    assert vol_g == pytest.approx(stats["Volatility"], rel=1e-12) and ret_g == pytest.approx(stats["Expected return"],
                                                                                            rel=1e-12)


def test_frontier_points_are_minimum_variance(moments):
    """Independent check: at each return on the frontier no fully invested portfolio has a lower variance.

    The minimum-variance portfolio for a target daily return m solves the constrained problem directly
    (Lagrange conditions: 2 Sigma w = a 1 + b mu, 1'w = 1, mu'w = m) with np.linalg.solve.
    """
    mu, Sigma = moments
    n = len(mu)
    ones = np.ones(n)
    K = np.zeros((n + 2, n + 2))
    K[:n, :n], K[:n, n], K[:n, n + 1], K[n, :n], K[n + 1, :n] = 2 * Sigma, -ones, -mu, ones, mu
    fr = pf.efficient_frontier(mu, Sigma)
    for branch in ("upper", "lower"):
        pts = fr[branch].iloc[::25]
        for vol, ret in zip(pts["volatility"], pts["expected return"]):
            w = np.linalg.solve(K, np.r_[np.zeros(n), 1.0, ret / 252])[:n]
            assert np.sqrt(w @ Sigma @ w * 252) == pytest.approx(vol, rel=1e-9)
    assert (fr["upper"]["expected return"].diff().dropna() > 0).all()                  # upper branch: return rises
    assert fr["upper"]["expected return"].iloc[0] == pytest.approx(fr["gmvp"][1])


def test_weights_path_matches_golden(moments, golden):
    mu, Sigma = moments
    g = golden["mv"]
    W = pf.weights_path(mu, Sigma, np.array(g["lambdas"]))
    np.testing.assert_array_equal(W, np.array(g["weights_path"]))
    np.testing.assert_array_equal(np.array(g["lambdas"]), np.logspace(0, 4, 50))


def test_lambda_grid():
    grid = pf.lambda_grid(0.5, 10_000, 81)
    assert len(grid) == 81 and grid[0] == pytest.approx(0.5) and grid[-1] == pytest.approx(10_000)
    assert np.allclose(np.diff(np.log(grid)), np.log(20_000) / 80)                       # evenly spaced in log


# ======================================================================== intercept decomposition (04 A7)
def test_intercept_decomposition_matches_golden(factor_data, golden):
    g = golden["min_norm"]
    F, rf, L = factor_data
    B, alpha, r2, E = pf.estimate_loadings(L, F)
    w = pf.minimum_norm_weights(B, g["target"])
    d = pf.intercept_decomposition(L, w, alpha, rf=rf)
    assert d["intercept (annualised)"] == pytest.approx(g["intercept_annual"], rel=1e-14)
    assert list(d["contributions (annualised)"].index) == list(g["intercept_contributions"])
    np.testing.assert_allclose(d["contributions (annualised)"].to_numpy(), list(g["intercept_contributions"].values()),
                               rtol=1e-14)
    assert d["contributions (annualised)"].sum() == pytest.approx(d["intercept (annualised)"], rel=1e-12)
    finals = {"portfolio": d["portfolio"], "factor": F[g["target"]],
              "portfolio minus intercept": d["portfolio minus intercept"]}
    for name, series in finals.items():      # growth of 1: exp(cumulative sum) of log returns; the factor compounds
        grow = pf.growth_path if name == "factor" else pf.log_growth
        assert grow(series)[-1] == pytest.approx(g["growth_final"][name], rel=1e-12), name
    total = d["portfolio"] + (1 - w.sum()) * rf                   # the cash remainder earns RF
    np.testing.assert_allclose(d["total"].to_numpy(), total.to_numpy(), rtol=0, atol=1e-15)
