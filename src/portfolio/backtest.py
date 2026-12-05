"""Rolling out-of-sample backtest of the three portfolios. Copied from notebook 05 (the engine cell).

GMVP and mean-variance use simple returns and Sigma; the minimum-norm portfolio follows notebook 04 (log
returns on the five factors, cash remainder at RF)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import MIN_TRADING_DAYS
from .factors import FACTOR_NAMES, align_with_factors, estimate_loadings, load_ff5
from .gmvp import gmvp_weights
from .mean_variance import mean_variance_weights
from .metrics import TRADING_DAYS, ann
from .min_norm import minimum_norm_weights, unit_vector


METHODS = ("gmvp", "mv", "mn")

def rebalance_schedule(n_days, train_days, hold_days):
    """List of (start, end) positions of the holding periods; training uses [start - train_days, start)."""
    if train_days < MIN_TRADING_DAYS:
        raise ValueError(f"train_days = {train_days} is below MIN_TRADING_DAYS = {MIN_TRADING_DAYS}.")
    if hold_days < 1:
        raise ValueError("hold_days must be at least 1.")
    if n_days <= train_days:
        raise ValueError(f"No test days: {n_days} days of returns but a training window of {train_days} days.")
    return [(s, min(s + hold_days, n_days)) for s in range(train_days, n_days, hold_days)]


def window_weights(R_tr, L_tr, F_tr, lam, target, methods=METHODS):
    """Weights of each method from ONE training window (no data after the window is used).

    GMVP and mean-variance use the simple returns R_tr (Sigma and mu); minimum-norm regresses the log returns L_tr on
    the five factors F_tr with an intercept (notebook 04's method).
    """
    n_days, n = R_tr.shape
    if n_days < MIN_TRADING_DAYS or n_days <= n:
        raise ValueError(f"Training window has {n_days} days for {n} stocks; need at least {MIN_TRADING_DAYS} days "
                         f"and more days than stocks.")
    S = R_tr.cov().to_numpy()
    m = R_tr.mean().to_numpy()
    W, B_ = {}, None
    if "gmvp" in methods:
        W["gmvp"] = gmvp_weights(S)
    if "mv" in methods:
        W["mv"] = mean_variance_weights(m, S, lam)
    if "mn" in methods:
        B_, *_ = estimate_loadings(L_tr, F_tr)
        W["mn"] = minimum_norm_weights(B_, target)
    return W, S, m, B_


def rolling_backtest(R, L, F_, rf, train_days, hold_days, lam, target, cost_bps=0.0, methods=METHODS):
    """Rolling out-of-sample backtest. Returns a dict with 'records', 'gross', 'net', 'turnover', 'gross_exposure'.

    R: simple returns (GMVP, mean-variance, the equal-weight benchmark); L: log returns and F_: the five factors
    (minimum-norm); rf: the daily risk-free rate (minimum-norm's cash remainder; may be None without "mn"). The
    minimum-norm daily return is w'l_t + (1 - sum(w)) RF_t: the weighted log returns of the positions (an
    approximation of their return, as in notebook 04) plus the remainder of capital earning RF.
    """
    if not (R.index.equals(L.index) and R.index.equals(F_.index) and (rf is None or R.index.equals(rf.index))):
        raise ValueError("simple returns, log returns, factors and RF must share the same dates.")
    if "mn" in methods and rf is None:
        raise ValueError("the minimum-norm backtest needs RF for the cash remainder.")
    sched = rebalance_schedule(len(R), train_days, hold_days)
    n = R.shape[1]
    Rn, Ln = R.to_numpy(), L.to_numpy()
    rfn = None if rf is None else rf.to_numpy()
    prev = {m_: np.zeros(n) for m_ in methods}
    records = []
    gross = {m_: np.empty(len(R) - sched[0][0]) for m_ in methods}
    net = {m_: np.empty(len(R) - sched[0][0]) for m_ in methods}
    off = sched[0][0]
    for j, (s, e) in enumerate(sched):
        W, S, m, B_ = window_weights(R.iloc[s - train_days:s], L.iloc[s - train_days:s], F_.iloc[s - train_days:s],
                                     lam, target, methods)
        rec = {"j": j, "s": s, "e": e, "train_start": R.index[s - train_days], "train_end": R.index[s - 1],
               "test_start": R.index[s], "test_end": R.index[e - 1], "n_test": e - s, "weights": W,
               "Sigma": S, "mu": m, "B": B_, "turnover": {}}
        for m_ in methods:
            if m_ == "mn":
                rets = Ln[s:e] @ W[m_] + (1.0 - W[m_].sum()) * rfn[s:e]
            else:
                rets = Rn[s:e] @ W[m_]
            turn = float(np.abs(W[m_] - prev[m_]).sum())
            rec["turnover"][m_] = turn
            gross[m_][s - off:e - off] = rets
            rets_net = rets.copy()
            rets_net[0] -= cost_bps / 1e4 * turn
            net[m_][s - off:e - off] = rets_net
            prev[m_] = W[m_]
        records.append(rec)
    idx = R.index[off:]
    bench = {"ew": R.iloc[off:].mean(axis=1).to_numpy()}
    if target in F_.columns:
        bench["factor"] = F_[target].iloc[off:].to_numpy()
    gross_df = pd.DataFrame({**gross, **bench}, index=idx)
    net_df = pd.DataFrame({**net, **bench}, index=idx)
    turnover = pd.DataFrame([r["turnover"] for r in records], index=[r["test_start"] for r in records])
    gexp = pd.DataFrame([{m_: float(np.abs(r["weights"][m_]).sum()) for m_ in methods} for r in records],
                        index=turnover.index)
    return {"records": records, "gross": gross_df, "net": net_df, "turnover": turnover, "gross_exposure": gexp,
            "train_days": train_days, "hold_days": hold_days, "lam": lam, "target": target, "methods": methods}


def growth_path(r):
    """Growth of 1 from daily returns; stops at zero (NaN afterwards) if the strategy is ruined."""
    g = np.cumprod(1 + np.asarray(r, dtype=float))
    hit = np.flatnonzero(g <= 0)
    if hit.size:
        g = g.copy(); g[hit[0]] = 0.0; g[hit[0] + 1:] = np.nan
    return g


def perf_stats(r, rf_=None):
    """Annualised arithmetic return, geometric return (if not ruined), volatility, Sharpe, max drawdown, ruin."""
    r = np.asarray(r, dtype=float)
    x = r - (0.0 if rf_ is None else np.asarray(rf_, dtype=float))
    g = growth_path(r)
    ruined = bool(np.isnan(g).any() or (g <= 0).any())
    peaks = np.maximum.accumulate(np.r_[1.0, np.nan_to_num(g, nan=0.0)])[1:]
    dd = -1.0 if ruined else float((g / peaks - 1).min())
    return {"ann. return (arith.)": r.mean() * TRADING_DAYS,
            "geometric return": np.nan if ruined else g[-1] ** (TRADING_DAYS / len(r)) - 1,
            "volatility": r.std(ddof=1) * ann,
            "Sharpe": x.mean() / x.std(ddof=1) * ann,
            "max drawdown": dd, "ruined": ruined}


# ======================================================================== phase 4: the app's Backtest tab
# Thin wrappers around rolling_backtest and the analysis steps of notebook 05 (A4, A5, A6, A9, B1), so the app can
# run ONE portfolio and its benchmark. GMVP and mean-variance need no factor data; minimum-norm does (05, step 1f).
BENCHMARK = {"gmvp": "ew", "mv": "ew", "mn": "factor"}


def stock_backtest(returns, method, train_days, hold_days, lam=1.0, cost_bps=0.0):
    """GMVP or mean-variance backtest on the stock returns alone: no factor data, no factor alignment.

    rolling_backtest takes log returns, factors and RF for the minimum-norm method and the factor benchmark only;
    here they are replaced by the returns themselves, an empty factor table on the same dates and no RF, so none of
    them is used. The result is identical to running rolling_backtest with factor inputs on the same dates.

    Args:
        returns: daily simple returns, dates x stocks.
        method: "gmvp" or "mv".
        train_days, hold_days, cost_bps: as in rolling_backtest.
        lam: risk aversion (used by "mv" only).

    Returns:
        rolling_backtest's dict; its "net" and "gross" tables hold the method and the equal-weight benchmark "ew".
    """
    if method not in ("gmvp", "mv"):
        raise ValueError(f"stock_backtest runs 'gmvp' or 'mv', got {method!r}.")
    no_factors = pd.DataFrame(index=returns.index)
    return rolling_backtest(returns, returns, no_factors, None, train_days, hold_days, lam, None, cost_bps,
                            methods=(method,))


def min_norm_backtest_inputs(log_returns, data_dir=None):
    """Notebook 05, step 1f, for the minimum-norm portfolio: log returns, the five factors and RF on common dates.

    Call check_factor_coverage first if the dates may lie outside the factor data.

    Returns:
        (L, F, rf): the log returns, the five factors and RF (for the cash remainder), on the common dates.
    """
    L, X = align_with_factors(log_returns, load_ff5(data_dir))
    return L, X[FACTOR_NAMES], X["RF"]


def min_norm_backtest(log_returns, train_days, hold_days, target, cost_bps=0.0, data_dir=None):
    """Minimum-norm backtest with the target factor as benchmark (notebook 05's engine, one method).

    Args:
        log_returns: daily log returns of the stocks (see data.load_log_returns).
        train_days, hold_days, cost_bps: as in rolling_backtest.
        target: the factor to mimic (one of the five factors).

    Returns:
        rolling_backtest's dict plus "inputs": (L, F, rf) on the factor-aligned dates. Its "mn" column is the total
        return w'l + (1 - sum(w)) RF; "factor" is the target factor's return. (The "ew" column is computed from the
        simple returns exp(l) - 1 and is not used for this method.)
    """
    L, F, rf = min_norm_backtest_inputs(log_returns, data_dir)
    bt = rolling_backtest(np.expm1(L), L, F, rf, train_days, hold_days, 1.0, target, cost_bps, methods=("mn",))
    bt["inputs"] = (L, F, rf)
    return bt


def _summary_row(r, rf, excess):
    s = perf_stats(r, None if (excess or rf == 0) else np.full(len(r), rf / TRADING_DAYS))
    return {"ann. return (arith.)": float(s["ann. return (arith.)"]), "geometric return": float(s["geometric return"]),
            "volatility": float(s["volatility"]), "Sharpe": float(s["Sharpe"]), "max drawdown": float(s["max drawdown"]),
            "ruined": s["ruined"]}


def backtest_summary(bt, method, rf=0.0):
    """Out-of-sample statistics of the method and its benchmark, as in notebook 05's table (B1).

    Args:
        bt: the result of stock_backtest, min_norm_backtest or rolling_backtest.
        method: "gmvp", "mv" or "mn"; the benchmark is equal weight ("ew") for the first two and the target factor
            ("factor") for minimum-norm.
        rf: annual risk-free rate for the Sharpe ratio of total returns (GMVP, mean-variance, equal weight and the
            minimum-norm portfolio, whose return includes the cash remainder at RF); the factor is an excess return
            already. 05's "Sharpe (RF = 0)" is rf = 0.

    Returns:
        {"gmvp" | "mv" | "mn": row, benchmark: row}; each row has "ann. return (arith.)", "geometric return" (NaN if
        ruined), "volatility", "Sharpe", "max drawdown", "ruined", "avg turnover" (excluding the first build from
        cash, as in 05) and "avg gross exposure" (1 for equal weight, NaN for the factor).
    """
    out = {}
    for key in (method, BENCHMARK[method]):
        row = _summary_row(bt["net"][key].to_numpy(), rf, key == "factor")
        in_methods = key in bt["methods"]
        row["avg turnover"] = float(bt["turnover"][key].iloc[1:].mean()) if in_methods else 0.0
        row["avg gross exposure"] = (float(bt["gross_exposure"][key].mean()) if in_methods
                                     else (1.0 if key == "ew" else np.nan))
        out[key] = row
    return out


def in_sample_summary(returns, w, rf=0.0, excess=False, cash_rf=None):
    """The same statistics for the whole-sample portfolio held over the whole sample (in-sample).

    Args:
        returns: the returns the weights were estimated from (log returns for minimum-norm).
        w: the whole-sample weights.
        rf: annual risk-free rate for the Sharpe ratio (as in backtest_summary).
        excess: True if the returns are excess returns already (no rf subtracted).
        cash_rf: optional daily RF on the same dates: adds the cash remainder, (1 - sum(w)) RF, to the return
            (minimum-norm, as in notebook 04).
    """
    w = np.asarray(w, dtype=float)
    r = returns.to_numpy() @ w
    if cash_rf is not None:
        r = r + (1.0 - w.sum()) * np.asarray(cash_rf, dtype=float)
    row = _summary_row(r, rf, excess)
    row["avg turnover"] = np.nan
    row["avg gross exposure"] = float(np.abs(w).sum())
    return row


def growth_drawdown(r):
    """Growth of 1, drawdown from the previous peak, and the ruin position (notebook 05, A9).

    Returns:
        (growth, drawdown, ruin): growth stops at 0 if the strategy is ruined (NaN afterwards); drawdown is -1 from
        the ruin on; ruin is the position of the first day at or below zero, or None.
    """
    gp = growth_path(r)
    peaks = np.maximum.accumulate(np.r_[1.0, np.nan_to_num(gp, nan=0.0)])[1:]
    dd = np.where(np.isnan(gp), -1.0, gp / peaks - 1)
    hit = np.flatnonzero(gp <= 0)
    return gp, dd, (int(hit[0]) if hit.size else None)


def predicted_vs_realised(bt, method):
    """Per holding period: what the training window predicted and what the next period delivered (05, A4 and A5).

    Returns:
        DataFrame indexed by the first test day of each holding period, with "predicted volatility" and "realised
        volatility" (annualised; NaN for a one-day period), and for "mv" also "predicted return" and "realised
        return" (annualised). Uses the gross (cost-free) returns, as 05 does.
    """
    recs = bt["records"]
    off0 = recs[0]["s"]
    g = bt["gross"][method].to_numpy()
    rows = []
    for r in recs:
        w = r["weights"][method]
        seg = g[r["s"] - off0:r["e"] - off0]
        row = {"predicted volatility": float(np.sqrt(w @ r["Sigma"] @ w) * ann),
               "realised volatility": float(np.std(seg, ddof=1) * ann) if r["n_test"] > 1 else np.nan}
        if method == "mv":
            row["predicted return"] = float(w @ r["mu"] * TRADING_DAYS)
            row["realised return"] = float(seg.mean() * TRADING_DAYS)
        rows.append(row)
    return pd.DataFrame(rows, index=pd.Index([r["test_start"] for r in recs], name="test start"))


def tracking_attribution(bt):
    """Out-of-sample tracking of the target factor and where the return gap came from (notebook 05, A6).

    Args:
        bt: the result of min_norm_backtest.

    Returns:
        dict with "tracking error" / "correlation" out-of-sample (of the total return w'l + (1 - sum(w)) RF against
        the factor) and "tracking error (in-sample)" / "correlation (in-sample)" of the whole-sample portfolio's total
        return; "realised exposures" (regression of the out-of-sample total return on the factors, with an
        intercept) and "target" (e_k); the annualised "portfolio return", "factor return" and "gap"; "factor part"
        (per factor), "stock-specific part" (per stock, largest absolute value first) and "cash part" (the cash
        remainder at RF), whose totals add up to the portfolio return. The split uses the whole test period's
        loadings (hindsight), as in 05.
    """
    L, F, rf = bt["inputs"]
    target, recs = bt["target"], bt["records"]
    off0 = recs[0]["s"]
    fnames, names = list(F.columns), list(L.columns)
    rp, fk = bt["gross"]["mn"].to_numpy(), bt["gross"]["factor"].to_numpy()
    F_te, L_te, rf_te = F.iloc[off0:].to_numpy(), L.iloc[off0:].to_numpy(), rf.iloc[off0:].to_numpy()
    te_oos = float(np.std(rp - fk, ddof=1) * ann)
    corr_oos = float(np.corrcoef(rp, fk)[0, 1])
    B_full, *_ = estimate_loadings(L, F)
    w_full = minimum_norm_weights(B_full, target)
    rp_in = L.to_numpy() @ w_full + (1.0 - w_full.sum()) * rf.to_numpy()
    te_in = float(np.std(rp_in - F[target].to_numpy(), ddof=1) * ann)
    corr_in = float(np.corrcoef(rp_in, F[target].to_numpy())[0, 1])
    Xte = np.column_stack([np.ones(len(rp)), F_te])
    c_te, *_ = np.linalg.lstsq(Xte, rp, rcond=None)
    W_daily = np.vstack([np.tile(r["weights"]["mn"], (r["n_test"], 1)) for r in recs])
    coef_s, *_ = np.linalg.lstsq(Xte, L_te, rcond=None)
    B_te = coef_s[1:]
    eps_te = L_te - F_te @ B_te
    cash_part = (1.0 - W_daily.sum(axis=1)) * rf_te
    expo_daily = W_daily @ B_te.T
    by_factor = pd.Series((expo_daily * F_te).mean(axis=0) * TRADING_DAYS, index=fnames, name="factor part")
    by_stock = pd.Series((W_daily * eps_te).mean(axis=0) * TRADING_DAYS, index=names, name="stock-specific part")
    by_stock = by_stock.reindex(by_stock.abs().sort_values(ascending=False).index)
    ann_p, ann_f = float(rp.mean() * TRADING_DAYS), float(fk.mean() * TRADING_DAYS)
    return {"tracking error": te_oos, "correlation": corr_oos, "tracking error (in-sample)": te_in,
            "correlation (in-sample)": corr_in,
            "realised exposures": pd.Series(c_te[1:], index=fnames, name="realised (out-of-sample)"),
            "target": pd.Series(unit_vector(len(fnames), fnames.index(target)), index=fnames, name="target"),
            "portfolio return": ann_p, "factor return": ann_f, "gap": ann_p - ann_f,
            "factor part": by_factor, "stock-specific part": by_stock,
            "factor part total": float(by_factor.sum()), "stock-specific total": float(by_stock.sum()),
            "cash part": float(cash_part.mean() * TRADING_DAYS)}
