"""Rolling out-of-sample backtest of the three portfolios. Copied from notebook 05 (the engine cell)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import MIN_TRADING_DAYS
from .factors import estimate_loadings
from .gmvp import gmvp_weights
from .mean_variance import mean_variance_weights
from .metrics import TRADING_DAYS, ann
from .min_norm import minimum_norm_weights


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


def window_weights(R_tr, EX_tr, F_tr, lam, target, add_intercept=True, methods=METHODS):
    """Weights of each method from ONE training window (no data after the window is used)."""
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
        B_, *_ = estimate_loadings(EX_tr, F_tr, add_intercept)
        W["mn"] = minimum_norm_weights(B_, target)
    return W, S, m, B_


def rolling_backtest(R, EX, F_, train_days, hold_days, lam, target, add_intercept=True, cost_bps=0.0,
                     methods=METHODS):
    """Rolling out-of-sample backtest. Returns a dict with 'records', 'gross', 'net', 'turnover', 'gross_exposure'."""
    if not (R.index.equals(EX.index) and R.index.equals(F_.index)):
        raise ValueError("returns, excess returns and factors must share the same dates.")
    sched = rebalance_schedule(len(R), train_days, hold_days)
    n = R.shape[1]
    Rn, EXn = R.to_numpy(), EX.to_numpy()
    prev = {m_: np.zeros(n) for m_ in methods}
    records = []
    gross = {m_: np.empty(len(R) - sched[0][0]) for m_ in methods}
    net = {m_: np.empty(len(R) - sched[0][0]) for m_ in methods}
    off = sched[0][0]
    for j, (s, e) in enumerate(sched):
        W, S, m, B_ = window_weights(R.iloc[s - train_days:s], EX.iloc[s - train_days:s], F_.iloc[s - train_days:s],
                                     lam, target, add_intercept, methods)
        rec = {"j": j, "s": s, "e": e, "train_start": R.index[s - train_days], "train_end": R.index[s - 1],
               "test_start": R.index[s], "test_end": R.index[e - 1], "n_test": e - s, "weights": W,
               "Sigma": S, "mu": m, "B": B_, "turnover": {}}
        for m_ in methods:
            rets = (EXn[s:e] if m_ == "mn" else Rn[s:e]) @ W[m_]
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
