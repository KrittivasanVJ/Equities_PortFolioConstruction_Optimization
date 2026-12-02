"""Minimum-norm factor-mimicking portfolio (notebook 04).

``minimum_norm_weights`` and ``unit_vector`` are copied unchanged; ``weightage_table`` is notebook 04's B1
"portfolio weightage" table (stocks plus cash) as a function returning a plain DataFrame.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def minimum_norm_weights(B, k):
    """Minimum-norm factor-mimicking weights: min w'w subject to B w = e_k, i.e. w = B' (B B')^{-1} e_k.

    Args:
        B: factor loadings, K x M (rows = factors, columns = stocks); a DataFrame or an array.
        k: the target factor, as a name (if B is a DataFrame) or a position 0..K-1.

    Returns:
        np.ndarray: the M weights (they need not sum to 1).

    Raises:
        ValueError: non-finite B, fewer stocks than factors, unknown target factor, or B B' not invertible.
    """
    factor_names = list(B.index) if isinstance(B, pd.DataFrame) else None
    Bm = np.asarray(B, dtype=float)
    # 1. checks
    if Bm.ndim != 2 or Bm.size == 0:
        raise ValueError(f"B must be a non-empty K x M matrix, got shape {Bm.shape}.")
    if not np.isfinite(Bm).all():
        raise ValueError("B contains non-finite values (NaN or inf).")
    K_, M_ = Bm.shape
    if K_ > M_:
        raise ValueError(f"Need at least as many stocks as factors: B has K = {K_} factors but only M = {M_} stocks.")
    if isinstance(k, str):
        if factor_names is None or k not in factor_names:
            raise ValueError(f"Unknown target factor {k!r}; available factors: {factor_names}.")
        k_pos = factor_names.index(k)
    else:
        k_pos = int(k)
        if not 0 <= k_pos < K_:
            raise ValueError(f"Target factor position {k} is out of range 0..{K_ - 1}.")
    # 2. B B' must be invertible
    G = Bm @ Bm.T
    cond = float(np.linalg.cond(G))
    if not np.isfinite(cond) or cond > 1.0 / np.finfo(float).eps:
        raise ValueError(f"B B' is numerically singular (condition number {cond:.2e}): the stocks' factor loadings "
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
        pd.DataFrame: rows = stocks sorted by weight (descending), then "Cash (T-bills at RF)" (1 - sum(w), which
        includes the proceeds of short positions), then "Total"; columns "weight (% of capital)" (a fraction),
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


def intercept_decomposition(excess, w, alpha, periods=252):
    """The portfolio's excess return and its intercept, as in notebook 04, A7.

    Args:
        excess: daily excess returns, dates x stocks (the regression sample).
        w: portfolio weights in the column order of `excess`.
        alpha: the per-stock intercepts from estimate_loadings (daily).

    Returns:
        dict with "portfolio" (daily excess return r_p = excess @ w), "portfolio minus intercept" (r_p - w'alpha),
        "intercept (annualised)" (w'alpha x 252) and "contributions (annualised)" (w_i alpha_i x 252 per stock,
        largest absolute value first; they add up to the intercept).
    """
    w = np.asarray(w, dtype=float)
    rp = pd.Series(excess.to_numpy() @ w, index=excess.index, name="portfolio")
    alpha_p = float(np.asarray(alpha, dtype=float) @ w)
    contrib = pd.Series(w * np.asarray(alpha, dtype=float) * periods, index=excess.columns, name="contribution")
    contrib = contrib.reindex(contrib.abs().sort_values(ascending=False).index)
    return {"portfolio": rp, "portfolio minus intercept": (rp - alpha_p).rename("portfolio minus intercept"),
            "intercept (annualised)": alpha_p * periods, "contributions (annualised)": contrib}
