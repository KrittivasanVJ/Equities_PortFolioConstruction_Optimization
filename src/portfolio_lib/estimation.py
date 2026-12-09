"""Sample moments of daily returns: the mean vector μ and the covariance matrix Σ.

    μ̂_i  = (1/T) Σ_t r_{t,i}
    Σ̂_ij = (1/(T-1)) Σ_t (r_{t,i} - μ̂_i)(r_{t,j} - μ̂_j)

Both are DAILY quantities (annualise for display only: mean × 252, volatility × √252).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import ILL_CONDITIONED_THRESHOLD
from .diagnostics import Notice, PortfolioInputError


def estimate_moments(returns: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Sample mean vector and covariance matrix of **daily** returns.

        μ̂_i  = (1/T) Σ_t r_{t,i}                              the average daily return
        Σ̂_ij = (1/(T−1)) Σ_t (r_{t,i} − μ̂_i)(r_{t,j} − μ̂_j)    how stocks i and j co-move

    Returns ``(mu, Sigma)`` as numpy arrays of shape ``(N,)`` and ``(N, N)``.
    """
    if not isinstance(returns, pd.DataFrame):
        raise TypeError("returns must be a pandas DataFrame (dates x tickers).")
    if returns.isna().any().any():
        raise PortfolioInputError("returns contains NaN values; drop or align them first.")
    if len(returns) < 2:
        raise PortfolioInputError("Need at least 2 observations to estimate a covariance matrix.")
    mu = returns.mean().to_numpy(dtype=float)  # μ̂: one average per column (stock)
    Sigma = returns.cov().to_numpy(dtype=float)  # Σ̂: divides by T − 1 (unbiased)
    return mu, Sigma


def correlation_from_covariance(Sigma: np.ndarray) -> np.ndarray:
    """Correlation matrix ρ_ij = Σ_ij / (σ_i σ_j), with an exact unit diagonal."""
    sd = np.sqrt(np.diag(Sigma))
    corr = Sigma / np.outer(sd, sd)
    np.fill_diagonal(corr, 1.0)
    return corr


@dataclass(frozen=True)
class CovarianceDiagnostics:
    """How safely Σ can be inverted.

    Attributes:
        condition_number: ratio of the largest to the smallest eigenvalue of Σ. The larger it
            is, the more small estimation errors in Σ are magnified into large swings in weights.
        min_eigenvalue: smallest eigenvalue (must be > 0 for Σ to be positive definite).
        notice: a warning for the user if Σ is ill-conditioned, otherwise ``None``.
    """

    condition_number: float
    min_eigenvalue: float
    notice: Notice | None


def covariance_diagnostics(Sigma: np.ndarray) -> CovarianceDiagnostics:
    """Condition number and smallest eigenvalue of Σ, with a notice if Σ is ill-conditioned."""
    S = np.asarray(Sigma, dtype=float)
    cond = float(np.linalg.cond(S))
    min_eig = float(np.linalg.eigvalsh(S).min())
    notice = None
    if np.isfinite(cond) and cond > ILL_CONDITIONED_THRESHOLD:
        notice = Notice(
            "ill_conditioned",
            f"The covariance matrix is ill-conditioned (condition number {cond:.1e}), so the "
            f"weights are very sensitive to small changes in the data. Remove near-duplicate "
            f"stocks or use a longer period.",
        )
    return CovarianceDiagnostics(condition_number=cond, min_eigenvalue=min_eig, notice=notice)
