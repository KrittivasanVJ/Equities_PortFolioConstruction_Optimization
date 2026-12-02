"""Mean-variance optimal portfolio (notebook 03).

``mean_variance_weights`` is copied unchanged from notebook 03. ``lambda_for_target_return``,
``lambda_for_target_vol`` and ``tangency_weights`` turn notebook 03's A6 and A7 calculations into functions, with
the same formulas evaluated in the same order; where the notebook printed a "skipped" message the library raises
``ValueError`` with that wording.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .gmvp import ILL_CONDITIONED

TRADING_DAYS = 252


def mean_variance_weights(mu, Sigma, lam):
    """Mean-variance optimal weights: maximise w'mu - (lam/2) w'Sigma w subject to w'1 = 1.

    Args:
        mu: mean returns, one per stock (same units and frequency as Sigma).
        Sigma: covariance matrix (N x N, N >= 2), symmetric and finite.
        lam: risk aversion, a finite number > 0.

    Returns:
        np.ndarray: the N weights w = (1/lam) Sigma^{-1} (mu - gamma 1), gamma = (A - lam) / C; they sum to 1.

    Raises:
        ValueError: invalid Sigma (as in gmvp_weights), mu of the wrong length or non-finite, lam not finite or <= 0.
    Issues warnings.warn if the condition number of Sigma exceeds ILL_CONDITIONED.
    """
    # 1. Sigma: the same checks and messages as gmvp_weights
    S = np.asarray(Sigma, dtype=float)
    if S.ndim != 2 or S.shape[0] != S.shape[1]:
        raise ValueError(f"Sigma must be a square matrix, got shape {S.shape}.")
    if S.shape[0] < 2:
        raise ValueError(f"Sigma must cover at least 2 stocks, got {S.shape[0]}.")
    if not np.isfinite(S).all():
        raise ValueError("Sigma contains non-finite values (NaN or inf).")
    scale = float(np.abs(S).max())
    if scale == 0.0:
        raise ValueError("Sigma is the zero matrix, which is singular.")
    if not np.allclose(S, S.T, rtol=1e-8, atol=1e-10 * scale):
        raise ValueError("Sigma must be symmetric.")
    # 2. mu
    m = np.asarray(mu, dtype=float)
    if m.shape != (S.shape[0],):
        raise ValueError(f"mu must be a vector of length {S.shape[0]}, got shape {m.shape}.")
    if not np.isfinite(m).all():
        raise ValueError("mu contains non-finite values (NaN or inf).")
    # 3. lambda
    try:
        lam_f = float(lam)
    except (TypeError, ValueError):
        raise ValueError(f"lam must be a finite number > 0, got {lam!r}.") from None
    if not np.isfinite(lam_f) or lam_f <= 0:
        raise ValueError(f"lam must be a finite number > 0, got {lam!r}.")
    # 1 (continued). conditioning
    cond = float(np.linalg.cond(S))
    if not np.isfinite(cond) or cond > 1.0 / np.finfo(float).eps:
        raise ValueError(f"Sigma is numerically singular (condition number {cond:.2e}); the mean-variance portfolio "
                         "is not defined. "
                         "Remove duplicate or collinear tickers, or use a longer sample.")
    if cond > ILL_CONDITIONED:
        warnings.warn(f"Sigma is ill-conditioned (condition number {cond:.2e}); mean-variance weights may be unstable.",
                      stacklevel=2)
    # 4. solve Sigma x = 1 and Sigma y = mu
    try:
        x = np.linalg.solve(S, np.ones(S.shape[0]))
        y = np.linalg.solve(S, m)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Sigma is singular; the mean-variance portfolio is not defined.") from exc
    # 5. A and C
    A, C = float(y.sum()), float(x.sum())
    if not np.isfinite(C) or C == 0.0:
        raise ValueError("C = 1' Sigma^-1 1 is zero or non-finite; the mean-variance portfolio is not defined.")
    # 6. gamma, 7. weights
    gamma = (A - lam_f) / C
    return (y - gamma * x) / lam_f


def _abcd(mu, Sigma):
    """A = 1' Sigma^-1 mu, B = mu' Sigma^-1 mu, C = 1' Sigma^-1 1, D = BC - A^2 (as in notebook 03, A2)."""
    mean_variance_weights(mu, Sigma, 1.0)                          # same input checks and messages
    mu = np.asarray(mu, dtype=float); Sigma = np.asarray(Sigma, dtype=float)
    x_one = np.linalg.solve(Sigma, np.ones(len(mu)))              # Sigma^{-1} 1
    y_mu = np.linalg.solve(Sigma, mu)                             # Sigma^{-1} mu
    A_, C_ = float(y_mu.sum()), float(x_one.sum())
    B_ = float(mu @ y_mu)
    D_ = B_ * C_ - A_ ** 2
    return A_, B_, C_, D_


def lambda_for_target_return(mu, Sigma, target_return, periods=TRADING_DAYS):
    """Risk aversion whose mean-variance portfolio has expected return `target_return` (notebook 03, A6).

    Args:
        mu, Sigma: daily mean vector and covariance matrix.
        target_return: annual target expected return (annualised as mean x periods).
        periods: trading days per year.

    Returns:
        float: lambda = D / (C (m - A/C)) with m the daily target.

    Raises:
        ValueError: invalid inputs, or a target not above the GMVP's expected return.
    """
    A_, B_, C_, D_ = _abcd(mu, Sigma)
    m_target = target_return / periods                         # daily target return
    if not m_target > A_ / C_:
        raise ValueError(f"Target return {target_return:.1%} is not above the GMVP's {A_ / C_ * periods:.2%}: "
                         f"no lambda > 0 delivers it.")
    return D_ / (C_ * (m_target - A_ / C_))


def lambda_for_target_vol(mu, Sigma, target_vol, periods=TRADING_DAYS):
    """Risk aversion whose mean-variance portfolio has volatility `target_vol` (notebook 03, A6).

    Args:
        mu, Sigma: daily mean vector and covariance matrix.
        target_vol: annual target volatility (annualised as daily volatility x sqrt(periods)).
        periods: trading days per year.

    Returns:
        float: lambda = sqrt(D / (C (v - 1/C))) with v the daily target variance.

    Raises:
        ValueError: invalid inputs, or a target below the GMVP's volatility.
    """
    A_, B_, C_, D_ = _abcd(mu, Sigma)
    v_target = target_vol ** 2 / periods                       # daily target variance
    if not v_target > 1 / C_:
        raise ValueError(f"Target volatility {target_vol:.1%} is below the GMVP's {np.sqrt(periods / C_):.2%}: "
                         f"no fully invested portfolio is that calm.")
    return float(np.sqrt(D_ / (C_ * (v_target - 1 / C_))))


def tangency_weights(mu, Sigma, rf=0.0, periods=TRADING_DAYS):
    """Maximum-Sharpe (tangency) portfolio among fully invested portfolios (notebook 03, A7).

    Args:
        mu, Sigma: daily mean vector and covariance matrix.
        rf: annual risk-free rate (the daily rate is rf / periods).
        periods: trading days per year.

    Returns:
        (w_tan, lam_tan): weights Sigma^{-1}(mu - rf 1) / 1'Sigma^{-1}(mu - rf 1), and lambda_tan = A - rf C, the
        risk aversion at which the mean-variance portfolio equals the tangency portfolio.

    Raises:
        ValueError: invalid inputs, or lambda_tan <= 0 (no tangency portfolio on the upper branch).
    """
    A_, B_, C_, D_ = _abcd(mu, Sigma)
    mu = np.asarray(mu, dtype=float); Sigma = np.asarray(Sigma, dtype=float)
    rf_d = rf / periods
    lam_tan = A_ - rf_d * C_
    if not lam_tan > 0:
        raise ValueError(f"lambda_tan = A - rf C = {lam_tan:.4g} <= 0: the risk-free rate ({rf:.2%}) is not below the "
                         f"GMVP's expected return ({A_ / C_ * periods:.2%}), so no tangency portfolio exists on the "
                         f"upper branch.")
    v_ex = np.linalg.solve(Sigma, mu - rf_d * np.ones(len(mu)))   # Sigma^{-1} (mu - rf 1)
    return v_ex / v_ex.sum(), lam_tan


def efficient_frontier(mu, Sigma, n_points=300, periods=TRADING_DAYS):
    """The analytical frontier in annualised volatility / return, framed as in notebook 03, A6.

    sigma^2(m) = (C m^2 - 2 A m + B) / D for each daily expected return m. The frame is 1.3 x the most volatile
    stock's annualised volatility; the upper (efficient) branch runs from the GMVP to the frame edge, the lower
    (inefficient) branch from the frame edge back to the GMVP, n_points each, as in A6's plot.

    Returns:
        dict with "upper" and "lower" (DataFrames with "volatility" and "expected return", annualised), "x_max"
        (the frame's volatility limit), "y_range" ((low, high) return limits of the frame, as in A6) and "gmvp"
        ((volatility, expected return) of the frontier tip).
    """
    A_, B_, C_, D_ = _abcd(mu, Sigma)
    mu = np.asarray(mu, dtype=float); Sigma = np.asarray(Sigma, dtype=float)
    ann_ = np.sqrt(periods)
    var_frontier = lambda m: (C_ * m ** 2 - 2 * A_ * m + B_) / D_
    sigma_d = np.sqrt(np.diag(Sigma))
    x_max = 1.3 * float(sigma_d.max() * ann_)
    v_max_d = (x_max / ann_) ** 2
    disc = A_ ** 2 - C_ * (B_ - D_ * v_max_d)
    m_hi, m_lo = (A_ + np.sqrt(disc)) / C_, (A_ - np.sqrt(disc)) / C_
    m_up, m_dn = np.linspace(A_ / C_, m_hi, n_points), np.linspace(m_lo, A_ / C_, n_points)
    branch = lambda m: pd.DataFrame({"volatility": np.sqrt(var_frontier(m) * periods), "expected return": m * periods})
    y_lo = min(m_lo, mu.min(), 0) * periods * 1.05 - 0.02
    y_hi = max(m_hi, mu.max()) * periods * 1.05
    return {"upper": branch(m_up), "lower": branch(m_dn), "x_max": x_max, "y_range": (float(y_lo), float(y_hi)),
            "gmvp": (float(np.sqrt(periods / C_)), float(A_ / C_ * periods))}


def lambda_grid(lo=0.5, hi=10_000, n=81):
    """Log-spaced risk-aversion grid from lo to hi (notebook 03, A5 uses np.logspace(0, 4, 50))."""
    return np.logspace(np.log10(lo), np.log10(hi), n)


def weights_path(mu, Sigma, lambdas):
    """Mean-variance weights for each lambda (notebook 03, A5: W_grid); one row per lambda, one column per stock."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                             # the same condition warning once per lambda
        return np.array([mean_variance_weights(mu, Sigma, lam_) for lam_ in lambdas])
