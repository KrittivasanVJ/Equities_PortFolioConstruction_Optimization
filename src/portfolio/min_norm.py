"""Minimum-norm factor-mimicking portfolio (notebook 04).

``minimum_norm_weights`` and ``unit_vector`` are copied unchanged from notebook 04; ``weightage_table`` is its B1
"portfolio weightage" table (stocks plus the cash remainder). The portfolio's return on capital is
w'r + (1 - sum(w)) RF, with r the stocks' daily log returns (a weighted sum of log returns approximates the
positions' return, as notebook 04 notes).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def minimum_norm_weights(B, k):
    """Minimum-norm factor-mimicking weights: min w'w subject to B w = e_k, i.e. w = B' (B B')^{-1} e_k.

    Args:
        B: factor loadings, K x M (rows = factors, columns = stocks); a DataFrame or an array. (A9 also passes a B
            with an extra RF row, to compare; RF is never a target.)
        k: the target factor, as a name (if B is a DataFrame) or a row position 0..K-1.

    Returns:
        np.ndarray: the M weights (they need not sum to 1).

    Raises:
        ValueError: non-finite B, fewer stocks than factors, RF or an unknown name as the target, or B B' not
        invertible.
    """
    row_names = list(B.index) if isinstance(B, pd.DataFrame) else None
    Bm = np.asarray(B, dtype=float)
    # 1. checks
    if Bm.ndim != 2 or Bm.size == 0:
        raise ValueError(f"B must be a non-empty K x M matrix, got shape {Bm.shape}.")
    if not np.isfinite(Bm).all():
        raise ValueError("B contains non-finite values (NaN or inf).")
    K_, M_ = Bm.shape
    if K_ > M_:
        raise ValueError(f"Need at least as many stocks as factors: {K_} factors but only {M_} stocks.")
    targets = ", ".join(r for r in row_names if r != "RF") if row_names else None
    if isinstance(k, str):
        if k == "RF":
            raise ValueError(f"RF is the risk-free rate, not a factor; choose one of {targets}")
        if row_names is None or k not in row_names:
            raise ValueError(f"Unknown target factor {k!r}; choose one of {targets}")
        k_pos = row_names.index(k)
    else:
        k_pos = int(k)
        if not 0 <= k_pos < K_:
            raise ValueError(f"Target factor position {k} is out of range 0..{K_ - 1}.")
        if row_names and row_names[k_pos] == "RF":
            raise ValueError(f"RF is the risk-free rate, not a factor; choose one of {targets}")
    # 2. B B' must be invertible
    G = Bm @ Bm.T
    cond = float(np.linalg.cond(G))
    if not np.isfinite(cond) or cond > 1.0 / np.finfo(float).eps:
        raise ValueError(f"B B' is numerically singular (condition number {cond:.2e}): the stocks' loadings "
                         "are linearly dependent, so the target exposures cannot be guaranteed.")
    e_k = np.zeros(K_); e_k[k_pos] = 1.0
    # 3. solve (B B') nu = e_k
    try:
        nu = np.linalg.solve(G, e_k)
    except np.linalg.LinAlgError as exc:
        raise ValueError("B B' is singular; the minimum-norm portfolio is not defined.") from exc
    # 4. w = B' nu
    return Bm.T @ nu


def unit_vector(K_, k_pos):
    e = np.zeros(K_); e[k_pos] = 1.0
    return e


def weightage_table(w, names, capital=100_000):
    """Stocks-plus-cash table of notebook 04 B1: weights per $1 of capital with the remainder in T-bills.

    Args:
        w: minimum-norm weights, one per stock (they need not sum to 1).
        names: the stock names, in the order of `w`.
        capital: illustrative capital in dollars for the dollar column.

    Returns:
        pd.DataFrame: rows = stocks sorted by weight (descending), then "Cash (T-bills at RF)" (the remainder of
        capital, 1 - sum(w), which earns RF and includes the proceeds of short positions), then "Total"; columns "weight (% of capital)" (a fraction),
        "dollars (of <capital>)" and "position" ("long", "short", "cash" or "borrowing"). Margin and borrowing
        costs are ignored.
    """
    w_mn = np.asarray(w, dtype=float)
    CAPITAL = capital
    w_sorted = pd.Series(w_mn, index=list(names)).sort_values(ascending=False)
    cash = 1.0 - float(w_mn.sum())                                 # remainder in T-bills (includes short-sale proceeds)
    alloc = pd.Series(list(w_sorted.to_numpy()) + [cash], index=list(w_sorted.index) + ["Cash (T-bills at RF)"])
    assert np.isclose(alloc.sum(), 1.0, rtol=0, atol=1e-12), "stocks plus cash must total 100% of capital"
    weightage = pd.DataFrame({
        "weight (% of capital)": alloc,
        f"dollars (of {CAPITAL:,})": alloc * CAPITAL,
        "position": ["short" if v < 0 else "long" for v in w_sorted] + ["cash" if cash >= 0 else "borrowing"],
    })
    weightage.loc["Total"] = [alloc.sum(), alloc.sum() * CAPITAL, ""]
    return weightage


def achieved_exposures(B, w):
    """Factor exposures B w actually achieved by weights w (one per factor; e_k for an exact mimicking portfolio)."""
    index = list(B.index) if isinstance(B, pd.DataFrame) else None
    return pd.Series(np.asarray(B, dtype=float) @ np.asarray(w, dtype=float), index=index, name="achieved exposure")


def intercept_decomposition(log_returns, w, alpha, rf=None, periods=252):
    """The portfolio's return and its intercept, as in notebook 04, A7.

    Args:
        log_returns: daily log returns, dates x stocks (the regression sample).
        w: portfolio weights in the column order of `log_returns`.
        alpha: the per-stock intercepts from estimate_loadings (daily).
        rf: optional daily risk-free rate on the same dates; adds the total return with the cash remainder.

    Returns:
        dict with "portfolio" (daily w'r of the stock positions), "portfolio minus intercept" (w'r - w'alpha),
        "intercept (annualised)" (w'alpha x 252), "contributions (annualised)" (w_i alpha_i x 252 per stock, largest
        absolute value first; they add up to the intercept) and, if rf is given, "total" (w'r + (1 - sum(w)) RF).
    """
    w = np.asarray(w, dtype=float)
    rp = pd.Series(log_returns.to_numpy() @ w, index=log_returns.index, name="portfolio")
    alpha_p = float(np.asarray(alpha, dtype=float) @ w)
    contrib = pd.Series(w * np.asarray(alpha, dtype=float) * periods, index=log_returns.columns, name="contribution")
    contrib = contrib.reindex(contrib.abs().sort_values(ascending=False).index)
    out = {"portfolio": rp, "portfolio minus intercept": (rp - alpha_p).rename("portfolio minus intercept"),
            "intercept (annualised)": alpha_p * periods, "contributions (annualised)": contrib}
    if rf is not None:
        out["total"] = (rp + (1.0 - w.sum()) * pd.Series(np.asarray(rf, dtype=float), index=rp.index)).rename("total")
    return out


def log_growth(r):
    """Growth of 1 from daily (weighted) log returns, exp(sum of r) (notebook 04, A7's portfolio line)."""
    return np.exp(np.cumsum(np.asarray(r, dtype=float)))
