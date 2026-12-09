"""The efficient frontier, and random portfolios to compare it with.

Sweeping the risk aversion λ moves the mean-variance portfolio along the upper branch of the
frontier: from very aggressive (small λ) to the GMVP (λ → ∞). Random fully invested portfolios
always lie on or inside the frontier, which makes the optimum visible.
"""

from __future__ import annotations

import numpy as np

from .portfolios import MeanVarianceFamily

# Each random portfolio moves away from equal weight by noise of its own scale, drawn
# log-uniformly between 0.5% and 50%, so the cloud covers near-equal mixes and bold bets alike.
RANDOM_NOISE_SCALE = (0.005, 0.5)


def risk_aversion_grid(low: float = 1.0, high: float = 1e4, per_decade: int = 20) -> np.ndarray:
    """Log-spaced values of λ from ``low`` to ``high`` (inclusive)."""
    decades = np.log10(high) - np.log10(low)
    return np.logspace(np.log10(low), np.log10(high), int(round(decades * per_decade)) + 1)


def frontier_points(
    family: MeanVarianceFamily, lambdas: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Daily expected return and daily variance of w(λ) for every λ in ``lambdas``."""
    means = np.array([family.expected_return(lam) for lam in lambdas])
    variances = np.array([family.variance(lam) for lam in lambdas])
    return means, variances


def random_portfolios(
    mu: np.ndarray, Sigma: np.ndarray, count: int = 600, seed: int = 0
) -> tuple[np.ndarray, np.ndarray]:
    """Daily expected return and variance of ``count`` random fully invested portfolios.

    Built as in notebook 02: w = (1/N)·1 + d, where d is random noise (with a log-uniform scale
    per portfolio) projected to sum to zero, so every portfolio still sums to 1.
    """
    rng = np.random.default_rng(seed)
    n = len(mu)
    noise = rng.standard_normal((count, n))
    low, high = RANDOM_NOISE_SCALE
    scale = np.exp(rng.uniform(np.log(low), np.log(high), size=count))
    displacement = scale[:, None] * noise
    displacement -= displacement.mean(axis=1, keepdims=True)  # project to sum zero
    weights = 1.0 / n + displacement
    means = weights @ mu
    variances = np.einsum("ij,jk,ik->i", weights, Sigma, weights)  # wᵀΣw for each row
    return means, variances
