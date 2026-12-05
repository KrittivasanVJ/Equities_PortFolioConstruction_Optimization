"""Parity tests: the `portfolio` library reproduces the notebooks (tests/golden, written by scripts/export_golden.py),
rejects the same bad input with the same messages, and satisfies the defining properties of each method."""
from __future__ import annotations

import ast
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import portfolio as pf
from conftest import DEFAULT_END, DEFAULT_START, DEFAULT_TICKERS, ROOT

RTOL = 1e-10


def close(actual, expected):
    np.testing.assert_allclose(np.asarray(actual, dtype=float), np.asarray(expected, dtype=float), rtol=RTOL, atol=0)


def raises(fragment, fn, *args, **kwargs):
    with pytest.raises(ValueError) as info:
        fn(*args, **kwargs)
    assert fragment in str(info.value), (fragment, str(info.value))


# ============================================================ import name and purity
def test_one_import_name():
    import portfolio_lib  # noqa: F401  (the compatibility layer for notebook 01; imported here only for this check)
    names = {"portfolio", "src.portfolio"} & set(sys.modules)
    assert names == {"portfolio"}, names
    assert portfolio_lib.load_returns is not pf.load_returns       # its own wrapper, built on the same package
    assert portfolio_lib._data is sys.modules["portfolio.data"]


def test_library_is_pure():
    """No print/display calls and no plotting, notebook or Streamlit imports inside src/portfolio/."""
    offenders = []
    for path in sorted((ROOT / "src" / "portfolio").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("print", "display"):
                offenders.append((path.name, node.func.id, node.lineno))
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] + ([node.module] if getattr(node, "module", None) else [])
                if any(m.split(".")[0] in ("matplotlib", "streamlit", "IPython", "plotly", "seaborn") for m in mods):
                    offenders.append((path.name, mods, node.lineno))
    assert not offenders, offenders


def test_fixture_returns_shape(returns):
    assert list(returns.columns) == DEFAULT_TICKERS and returns.shape == (1254, 8)
    assert returns.index[0] == pd.Timestamp("2021-01-05") and returns.index[-1] == pd.Timestamp("2025-12-31")


# ============================================================ golden values: GMVP (notebook 02)
def test_gmvp_golden(golden, moments):
    g = golden["gmvp"]
    mu, Sigma = moments
    close(mu, g["mu"]); close(Sigma.ravel(), g["Sigma"])
    w = pf.gmvp_weights(Sigma)
    close(w, g["weights_gmvp_function"])                  # notebook 02's gmvp_weights(Sigma)
    close(w, g["weights"])                                # its official (hand-elimination) weights, within rtol
    w_official = np.asarray(g["weights"])                 # the notebook's helpers were applied to the official weights
    for label, wv in [("GMVP", w_official), ("Equal weight", np.full(len(w), 1 / len(w)))]:
        stats = pf.annualised_stats(wv, mu, Sigma, rf=g["rf"])
        for key, value in g["stats"][label].items():
            close(stats[key], value)
    close(pf.risk_contributions(w_official, Sigma), g["risk_contrib_gmvp"])
    close(pf.risk_contributions(np.full(len(w), 1.0 / len(w)), Sigma), g["risk_contrib_equal_weight"])


# ============================================================ golden values: mean-variance (notebook 03)
def test_mean_variance_golden(golden, moments):
    g = golden["mv"]
    mu, Sigma = moments
    close(pf.mean_variance_weights(mu, Sigma, g["lam"]), g["weights_lam"])
    assert g["have_tangency"]
    w_tan, lam_tan = pf.tangency_weights(mu, Sigma, rf=g["rf"])
    close(w_tan, g["weights_tangency"]); close(lam_tan, g["lam_tan"])
    close(pf.lambda_for_target_return(mu, Sigma, g["target_return"]), g["lam_for_target_return"])
    close(pf.lambda_for_target_vol(mu, Sigma, g["target_vol"]), g["lam_for_target_vol"])


# ============================================================ golden values: minimum-norm (notebook 04)
def test_minimum_norm_golden(golden, factor_data):
    g = golden["min_norm"]
    F, rf, L = factor_data
    assert list(F.columns) == g["factors"] and "RF" not in F.columns
    B, alpha, r2, E = pf.estimate_loadings(L, F)
    close(B.to_numpy().ravel(), np.ravel(g["B"])); close(alpha, g["alpha"]); close(r2, g["r2"])
    for factor, expected in g["weights_by_factor"].items():
        close(pf.minimum_norm_weights(B, factor), expected)
    w = pf.minimum_norm_weights(B, g["target"])
    close(w, g["weights_target"])
    table = pf.weightage_table(w, list(B.columns), capital=g["capital"])
    assert list(table.index) == g["weightage"]["index"] and list(table["position"]) == g["weightage"]["position"]
    assert table.columns[1] == g["weightage"]["dollars_column"]
    close(table.iloc[:, 0], g["weightage"]["weight"]); close(table.iloc[:, 1], g["weightage"]["dollars"])
    close(table.loc["Cash (T-bills at RF)"].iloc[0], g["cash"])


# ============================================================ golden values: backtest (notebook 05)
def test_backtest_golden(golden, returns, factor_data):
    g = golden["backtest"]
    s = g["settings"]
    F, rf, L = factor_data
    r = returns.loc[L.index]
    bt = pf.rolling_backtest(r, L, F, rf, s["TRAIN_DAYS"], s["HOLD_DAYS"], s["LAM"], s["TARGET_FACTOR"],
                             s["COST_BPS"])
    assert len(bt["records"]) == g["n_rebalances"] and str(bt["net"].index[0].date()) == g["first_test_day"]
    net, off = bt["net"], bt["records"][0]["s"]
    labels = {"GMVP": "gmvp", f"Mean-variance (lambda = {s['LAM']:g})": "mv", "Equal weight": "ew",
              f"Minimum-norm ({s['TARGET_FACTOR']})": "mn", f"{s['TARGET_FACTOR']} factor": "factor"}
    assert set(labels) == set(g["summary"])
    for label, key in labels.items():
        exp = g["summary"][label]
        st = pf.perf_stats(net[key])
        stx = st if key == "factor" else pf.perf_stats(net[key], rf.iloc[off:])      # mn: total return, like GMVP
        close(st["ann. return (arith.)"], exp["ann. return (arith.)"])
        assert exp["geometric return"] == ("ruined" if st["ruined"] else f"{st['geometric return']:+.2%}")
        close(st["volatility"], exp["volatility"]); close(st["Sharpe"], exp["Sharpe (RF = 0)"])
        close(stx["Sharpe"], exp["Sharpe (excess over RF)"]); close(st["max drawdown"], exp["max drawdown"])
        turnover = bt["turnover"][key].iloc[1:].mean() if key in pf.METHODS else 0.0
        close(turnover, exp["avg turnover"])
        if key in pf.METHODS:
            close(bt["gross_exposure"][key].mean(), exp["avg gross exposure"])
    te = np.std(net["mn"] - net["factor"], ddof=1) * np.sqrt(pf.TRADING_DAYS)
    close(te, g["tracking_error"]); close(np.corrcoef(net["mn"], net["factor"])[0, 1], g["tracking_corr"])


# ============================================================ bad input: data pipeline (notebook 02, Part 1)
def test_load_returns_guards(cache_copy, tmp_path):
    raises("must be before", pf.load_returns, DEFAULT_TICKERS, "2025-06-01", "2025-01-01", cache_path=cache_copy)
    raises("is in the future", pf.load_returns, DEFAULT_TICKERS, "2099-01-01", "2099-06-01", cache_path=cache_copy)
    raises("No tickers supplied", pf.load_returns, [], DEFAULT_START, DEFAULT_END, cache_path=cache_copy)
    raises("At least 2 tickers", pf.load_returns, ["AAPL"], DEFAULT_START, DEFAULT_END, cache_path=cache_copy)
    raises("at least 60 are required", pf.load_returns, DEFAULT_TICKERS, "2025-12-01", "2025-12-31",
           cache_path=cache_copy)
    # days <= tickers needs more tickers than days: a synthetic cache in tmp_path (as in notebook 01)
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2024-01-02", periods=66)
    cols = [f"T{i:03d}" for i in range(70)]
    fake = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (66, 70)), axis=0)), index=dates, columns=cols)
    fake.index.name = "Date"
    fake.to_csv(tmp_path / "fake.csv")
    raises("is not greater than the number of tickers", pf.load_returns, cols, dates[0], dates[-1],
           cache_path=tmp_path / "fake.csv")


def test_invalid_ticker_dropped_with_warning(cache_copy, monkeypatch, tmp_path):
    """Yahoo returns no data for an invalid ticker (simulated offline): dropped with a warning, cache not written."""
    import yfinance
    monkeypatch.setattr(yfinance, "download", lambda *a, **k: pd.DataFrame())
    cache = tmp_path / "prices.csv"
    cache.write_bytes(Path(cache_copy).read_bytes())
    before = cache.read_bytes()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = pf.load_returns(DEFAULT_TICKERS + ["ZZZZ123"], DEFAULT_START, DEFAULT_END, cache_path=cache)
    assert any("No price data returned for ['ZZZZ123']" in str(w.message) for w in caught)
    assert list(r.columns) == DEFAULT_TICKERS and cache.read_bytes() == before


def test_clean_tickers_and_covers():
    assert pf.clean_tickers([" aapl", "MSFT", "AAPL", "", "msft ", "KO"]) == ["AAPL", "MSFT", "KO"]
    assert pf.clean_tickers("jpm") == ["JPM"]
    assert pf.covers(pd.Series([1.0, 2.0], index=pd.to_datetime(["2021-01-04", "2025-12-31"])),
                     pd.Timestamp("2021-01-01"), pd.Timestamp("2025-12-31"))
    assert not pf.covers(pd.Series([1.0], index=pd.to_datetime(["2023-01-03"])),
                         pd.Timestamp("2021-01-01"), pd.Timestamp("2023-01-03"))


# ============================================================ bad input: GMVP (02 B3e) and mean-variance (03 B3j)
SIGMA_CASES = [(np.ones((2, 3)), "square"), (np.array([[0.04]]), "at least 2"),
               (np.array([[1.0, 0.2], [0.9, 1.0]]), "symmetric"), (np.array([[1.0, np.nan], [np.nan, 1.0]]), "non-finite"),
               (np.ones((3, 3)), "singular"), (np.zeros((3, 3)), "singular")]


@pytest.mark.parametrize("bad, fragment", SIGMA_CASES)
def test_gmvp_rejects_bad_sigma(bad, fragment):
    raises(fragment, pf.gmvp_weights, bad)


@pytest.mark.parametrize("bad, fragment", SIGMA_CASES)
def test_mean_variance_rejects_bad_sigma(bad, fragment):
    raises(fragment, pf.mean_variance_weights, np.zeros(bad.shape[-1] if bad.ndim == 2 else 1), bad, 5.0)


def test_duplicate_ticker_and_ill_conditioned(returns):
    dup = returns[["AAPL", "AAPL", "MSFT"]]
    raises("singular", pf.gmvp_weights, dup.cov().to_numpy())
    raises("singular", pf.mean_variance_weights, dup.mean().to_numpy(), dup.cov().to_numpy(), 5.0)
    ill = np.diag([1.0, 1e-12])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        w_g = pf.gmvp_weights(ill)
        w_m = pf.mean_variance_weights(np.array([1e-3, 1e-9]), ill, 5.0)
    msgs = [str(w.message) for w in caught]
    assert any("ill-conditioned" in m and "GMVP weights may be unstable" in m for m in msgs)
    assert any("ill-conditioned" in m and "mean-variance weights may be unstable" in m for m in msgs)
    assert np.isclose(w_g.sum(), 1.0) and np.isclose(w_m.sum(), 1.0)


@pytest.mark.parametrize("bad_lam", [0.0, -1.0, np.inf, np.nan, "abc"])
def test_mean_variance_rejects_bad_lambda(moments, bad_lam):
    mu, Sigma = moments
    raises("lam must be", pf.mean_variance_weights, mu, Sigma, bad_lam)


def test_mean_variance_rejects_bad_mu(moments):
    mu, Sigma = moments
    raises("mu must be a vector", pf.mean_variance_weights, mu[:-1], Sigma, 5.0)
    raises("mu contains non-finite", pf.mean_variance_weights, np.where(np.arange(len(mu)) == 0, np.nan, mu), Sigma, 5.0)


def test_target_and_tangency_errors(moments):
    mu, Sigma = moments
    raises("is not above the GMVP's", pf.lambda_for_target_return, mu, Sigma, 0.01)
    raises("is below the GMVP's", pf.lambda_for_target_vol, mu, Sigma, 0.05)
    raises("no tangency portfolio exists", pf.tangency_weights, mu, Sigma, rf=0.50)


# ============================================================ bad input: factors and minimum-norm (04 B2h)
def test_minimum_norm_and_factor_errors(factor_data):
    F, rf, L = factor_data
    B, *_ = pf.estimate_loadings(L, F)
    K = len(B)
    raises("5 factors but only 4 stocks", pf.minimum_norm_weights, B.iloc[:, :K - 1], "HML")
    raises("RF is the risk-free rate, not a factor", pf.minimum_norm_weights, B, "RF")
    raises("Unknown target factor", pf.minimum_norm_weights, B, "XYZ")
    B_nan = B.copy(); B_nan.iloc[0, 0] = np.nan
    raises("non-finite", pf.minimum_norm_weights, B_nan, "HML")
    B_dep = pd.concat([B, B.iloc[[0]].rename(index={B.index[0]: "copy"})])
    raises("numerically singular", pf.minimum_norm_weights, B_dep, "HML")
    factors_all = pf.load_ff5()
    raises("outside the factor data", pf.check_factor_coverage, "2021-01-01", "2026-12-31", factors_all)
    raises("outside the factor data", pf.check_factor_coverage, "1900-01-01", "2021-12-31", factors_all)
    raises("must have exactly the same dates", pf.estimate_loadings, L.iloc[1:], F)
    F_const = F.copy(); F_const["HML"] = 0.001                       # a constant regressor: collinear with the intercept
    raises("the loadings are not identified", pf.estimate_loadings, L, F_const)


def test_factor_files_parse():
    X = pf.load_ff5()
    assert list(X.columns) == ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"] == list(pf.FF5_COLUMNS)
    assert list(pf.FACTOR_NAMES) == ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]
    assert X.index[-1] == pd.Timestamp("2026-08-31")
    assert not X.isna().any().any() and X.abs().to_numpy().max() < 1                     # decimals, not percent


# ============================================================ bad input: backtest (05 B2h)
def test_backtest_guards(returns, factor_data):
    F, rf, L = factor_data
    r = returns.loc[L.index]
    raises("below MIN_TRADING_DAYS", pf.rolling_backtest, r, L, F, rf, 30, 21, 5.0, "HML")
    raises("No test days", pf.rolling_backtest, r, L, F, rf, len(r), 21, 5.0, "HML")
    raises("Training window has 40 days", pf.window_weights, r.iloc[:40], L.iloc[:40], F.iloc[:40], 5.0, "HML")
    few = list(r.columns[:4])
    raises("5 factors but only 4 stocks", pf.rolling_backtest, r[few], L[few], F, rf, 252, 21, 5.0, "HML",
           methods=("mn",))
    raises("needs RF for the cash remainder", pf.rolling_backtest, r, L, F, None, 252, 21, 5.0, "HML",
           methods=("mn",))
    raises("must share the same dates", pf.rolling_backtest, r.iloc[1:], L, F, rf, 252, 21, 5.0, "HML")


def test_ruin_handling():
    st = pf.perf_stats(np.array([0.01, -1.5, 0.02]))
    assert st["ruined"] and st["max drawdown"] == -1.0 and np.isnan(st["geometric return"])
    g = pf.growth_path([0.01, -1.5, 0.02])
    assert g[1] == 0.0 and np.isnan(g[2])


# ============================================================ properties
def test_budget_and_exposure_properties(moments, factor_data):
    mu, Sigma = moments
    assert np.isclose(pf.gmvp_weights(Sigma).sum(), 1.0, rtol=0, atol=1e-12)
    for lam in np.logspace(0, 4, 50):
        assert np.isclose(pf.mean_variance_weights(mu, Sigma, lam).sum(), 1.0, rtol=0, atol=1e-12)
    F, rf, L = factor_data
    B, *_ = pf.estimate_loadings(L, F)
    for k, factor in enumerate(B.index):
        np.testing.assert_allclose(B.to_numpy() @ pf.minimum_norm_weights(B, factor), pf.unit_vector(len(B), k),
                                   rtol=0, atol=1e-10)
    table = pf.weightage_table(pf.minimum_norm_weights(B, "HML"), list(B.columns))
    assert np.isclose(table.iloc[:-1, 0].sum(), 1.0, rtol=0, atol=1e-12) and table.loc["Total"].iloc[0] == pytest.approx(1)


def test_target_inversions_hit_their_targets(moments):
    mu, Sigma = moments
    lam_r = pf.lambda_for_target_return(mu, Sigma, 0.25)
    w_r = pf.mean_variance_weights(mu, Sigma, lam_r)
    assert np.isclose(w_r @ mu * 252, 0.25, rtol=1e-10)
    lam_v = pf.lambda_for_target_vol(mu, Sigma, 0.20)
    w_v = pf.mean_variance_weights(mu, Sigma, lam_v)
    assert np.isclose(np.sqrt(w_v @ Sigma @ w_v * 252), 0.20, rtol=1e-10)
    w_tan, lam_tan = pf.tangency_weights(mu, Sigma)
    np.testing.assert_allclose(w_tan, pf.mean_variance_weights(mu, Sigma, lam_tan), rtol=1e-10, atol=1e-13)


def test_allocate_shares_properties(moments, cache_copy):
    mu, Sigma = moments
    prices = pd.read_csv(cache_copy, index_col=0, parse_dates=True).iloc[-1][DEFAULT_TICKERS]
    w = pd.Series(pf.mean_variance_weights(mu, Sigma, 5.0), index=DEFAULT_TICKERS)
    capital = 100_000
    pos, cash = pf.allocate_shares(w, prices, capital)
    assert (pos["shares"] == np.trunc(pos["shares"])).all()                  # whole shares
    assert (pos["value"].abs() <= (w * capital).abs() + 1e-9).all()          # rounding towards zero never overshoots
    assert np.isclose(pos["value"].sum() + cash, capital, rtol=0, atol=1e-6)
    assert abs(cash - capital * (1 - w.sum())) <= prices.sum()               # leftover is at most one share each
    pos_f, cash_f = pf.allocate_shares(w, prices, capital, whole_shares=False)
    np.testing.assert_allclose(pos_f["value"], w * capital, rtol=1e-12)
    assert np.isclose(cash_f, capital * (1 - w.sum()), rtol=0, atol=1e-6)


def test_allocate_shares_warns_when_a_position_vanishes(cache_copy):
    prices = pd.read_csv(cache_copy, index_col=0, parse_dates=True).iloc[-1][["AAPL", "KO"]]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pos, _ = pf.allocate_shares(pd.Series({"AAPL": 1e-6, "KO": 0.5}), prices, 10_000)
    assert any("['AAPL']" in str(w.message) and "round to 0 whole shares" in str(w.message) for w in caught)
    assert pos.loc["AAPL", "shares"] == 0
    raises("No price for", pf.allocate_shares, pd.Series({"AAPL": 0.5, "XYZ": 0.5}), prices, 10_000)


def test_allocate_shares_matches_weightage_cash_for_minimum_norm(factor_data, cache_copy):
    """Fractional shares reproduce the weightage table's cash exactly; whole shares differ by at most one share each."""
    F, rf, L = factor_data
    B, *_ = pf.estimate_loadings(L, F)
    w = pd.Series(pf.minimum_norm_weights(B, "HML"), index=B.columns)
    capital = 100_000
    table = pf.weightage_table(w.to_numpy(), list(w.index), capital=capital)
    cash_table = table.loc["Cash (T-bills at RF)"].iloc[1]                  # dollars
    prices = pd.read_csv(cache_copy, index_col=0, parse_dates=True).iloc[-1][list(w.index)]
    _, cash_frac = pf.allocate_shares(w, prices, capital, whole_shares=False)
    assert np.isclose(cash_frac, cash_table, rtol=1e-12, atol=1e-6)
    _, cash_whole = pf.allocate_shares(w, prices, capital)
    assert abs(cash_whole - cash_table) <= prices.sum()
