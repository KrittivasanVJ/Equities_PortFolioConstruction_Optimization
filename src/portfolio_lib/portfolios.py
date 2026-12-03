"""The three portfolio construction methods of the project guideline, each in closed form.

Notation
    N      number of stocks;  K  number of factors
    μ      (N,)  mean daily returns          Σ   (N×N) covariance of daily returns
    1      (N,)  vector of ones — NOT the identity matrix, as the guideline misprints
    B      (N×K) factor loadings: row i holds stock i's exposure to each factor
    e_k    (K,)  k-th unit vector

Short selling is allowed: weights are unconstrained except where a formula says otherwise,
and negative weights are short positions, not bugs. No inverse is ever formed: every Σ⁻¹v is
computed by solving the linear system Σx = v with ``np.linalg.solve``.

1. Global Minimum-Variance Portfolio (GMVP)
       min  wᵀΣw   subject to  wᵀ1 = 1        ⟹   w = Σ⁻¹1 / (1ᵀΣ⁻¹1)

2. Mean-Variance Optimal Portfolio
       max  wᵀμ − (λ/2)·wᵀΣw   subject to  wᵀ1 = 1,   0 < λ < ∞
   ⟹   w = (1/λ)·Σ⁻¹(μ − γ1)   with   γ = (A − λ)/C,   A = 1ᵀΣ⁻¹μ,   C = 1ᵀΣ⁻¹1.
   (The guideline prints γ = ((1/λ)A − 1)/C, which lacks a factor λ: with it the weights sum
   to 1 only when λ = 1.) Substituting γ gives the decomposition
       w(λ) = w_GMVP + z/λ,   z = Σ⁻¹μ − (A/C)·Σ⁻¹1   (a zero-cost tilt: 1ᵀz = 0).

3. Minimum-Norm Portfolio
       min  wᵀw   subject to  Bᵀw = e_k       ⟹   w = B(BᵀB)⁻¹e_k
   (The guideline prints Bᵀ(BᵀB)⁻¹e_k, which does not conform for an N×K matrix.) It is the
   smallest portfolio with exposure 1 to factor k and exposure 0 to every other factor. It has
   no budget constraint, so its weights need not sum to 1.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .diagnostics import PortfolioInputError

# A matrix whose condition number exceeds 1/ε (ε = machine precision) is singular in practice.
_SINGULAR_CONDITION = 1.0 / np.finfo(float).eps


# --------------------------------------------------------------------------- #
# Input validation (shared by all three methods)
# --------------------------------------------------------------------------- #
def _as_covariance(Sigma, method: str) -> np.ndarray:
    """Σ as a float array, after checking it is a usable covariance matrix."""
    S = np.asarray(Sigma, dtype=float)
    if S.ndim != 2 or S.shape[0] != S.shape[1]:
        raise PortfolioInputError(f"Sigma must be a square matrix, got shape {S.shape}.")
    if S.shape[0] < 2:
        raise PortfolioInputError(f"Sigma must cover at least 2 stocks, got {S.shape[0]}.")
    if not np.isfinite(S).all():
        raise PortfolioInputError("Sigma contains non-finite values (NaN or inf).")
    scale = float(np.abs(S).max())
    if scale == 0.0:
        raise PortfolioInputError("Sigma is the zero matrix, which is singular.")
    # The tolerance is relative to the matrix scale: daily covariances are ~1e-4, so
    # np.allclose's default atol=1e-8 would wave through visibly asymmetric matrices.
    if not np.allclose(S, S.T, rtol=1e-8, atol=1e-10 * scale):
        raise PortfolioInputError("Sigma must be symmetric.")
    cond = float(np.linalg.cond(S))
    if not np.isfinite(cond) or cond > _SINGULAR_CONDITION:
        raise PortfolioInputError(
            f"Sigma is numerically singular (condition number {cond:.2e}); the {method} is not "
            f"defined. Remove duplicate or collinear tickers, or use a longer sample."
        )
    return S


def _as_vector(values, length: int, name: str) -> np.ndarray:
    """A finite float vector of the given length."""
    v = np.asarray(values, dtype=float)
    if v.shape != (length,):
        raise PortfolioInputError(
            f"{name} must be a vector of length {length}, got shape {v.shape}."
        )
    if not np.isfinite(v).all():
        raise PortfolioInputError(f"{name} contains non-finite values (NaN or inf).")
    return v


def _as_risk_aversion(lam) -> float:
    """λ as a float; it must be finite and strictly positive (λ ≤ 0 would reward risk)."""
    try:
        value = float(lam)
    except (TypeError, ValueError):
        raise PortfolioInputError(f"lambda must be a finite number > 0, got {lam!r}.") from None
    if not np.isfinite(value) or value <= 0:
        raise PortfolioInputError(f"lambda must be a finite number > 0, got {lam!r}.")
    return value


def _solve(matrix: np.ndarray, rhs: np.ndarray, method: str) -> np.ndarray:
    """Solve matrix · x = rhs, turning a numerical failure into a clear input error."""
    try:
        return np.linalg.solve(matrix, rhs)
    except np.linalg.LinAlgError as exc:
        raise PortfolioInputError(f"The system is singular; the {method} is not defined.") from exc


# --------------------------------------------------------------------------- #
# 1. Global Minimum-Variance Portfolio
# --------------------------------------------------------------------------- #
def gmvp_weights(Sigma) -> np.ndarray:
    """GMVP weights  w = Σ⁻¹1 / (1ᵀΣ⁻¹1).

    Args:
        Sigma: covariance matrix of daily returns (N×N, N ≥ 2).

    Returns:
        The N weights; they sum to 1 (negative = short position).

    Raises:
        PortfolioInputError: Σ is not a usable covariance matrix.
    """
    S = _as_covariance(Sigma, "GMVP")
    x = _solve(S, np.ones(S.shape[0]), "GMVP")  # x = Σ⁻¹1 (the "raw" weights)
    total = float(x.sum())  # 1ᵀΣ⁻¹1
    if not np.isfinite(total) or total == 0.0:
        raise PortfolioInputError("1ᵀΣ⁻¹1 is zero or non-finite; the GMVP is not defined.")
    return x / total  # normalise so the weights sum to 1


# --------------------------------------------------------------------------- #
# 2. Mean-Variance Optimal Portfolio
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class MeanVarianceFamily:
    """The whole family of mean-variance portfolios, one for each risk aversion λ > 0.

    Solving Σx = 1 and Σy = μ once gives every member:

        w(λ) = w_gmvp + tilt/λ
        daily expected return   m(λ) = A/C + D/(C·λ)
        daily variance          v(λ) = 1/C + D/(C·λ²)

    Attributes:
        w_gmvp: the GMVP, the λ → ∞ limit (built from Σ alone).
        tilt: the zero-cost long/short portfolio z = Σ⁻¹μ − (A/C)·Σ⁻¹1 (its weights sum to 0).
        A, B, C, D: A = 1ᵀΣ⁻¹μ, B = μᵀΣ⁻¹μ, C = 1ᵀΣ⁻¹1, D = BC − A² (≥ 0 by Cauchy–Schwarz).
    """

    w_gmvp: np.ndarray
    tilt: np.ndarray
    A: float
    B: float
    C: float
    D: float

    def gamma(self, lam: float) -> float:
        """The budget multiplier γ = (A − λ)/C."""
        return (self.A - _as_risk_aversion(lam)) / self.C

    def weights(self, lam: float) -> np.ndarray:
        """w(λ) = (1/λ)·Σ⁻¹(μ − γ1) = w_gmvp + tilt/λ."""
        return self.w_gmvp + self.tilt / _as_risk_aversion(lam)

    def expected_return(self, lam: float) -> float:
        """Daily expected return of w(λ): A/C + D/(C·λ)."""
        return self.A / self.C + self.D / (self.C * _as_risk_aversion(lam))

    def variance(self, lam: float) -> float:
        """Daily variance of w(λ): 1/C + D/(C·λ²)."""
        return 1.0 / self.C + self.D / (self.C * _as_risk_aversion(lam) ** 2)


def mean_variance_family(mu, Sigma) -> MeanVarianceFamily:
    """Solve once for the GMVP and the tilt, from which every w(λ) follows.

    Raises:
        PortfolioInputError: Σ is not a usable covariance matrix, or μ has the wrong shape.
    """
    S = _as_covariance(Sigma, "mean-variance portfolio")
    m = _as_vector(mu, S.shape[0], "mu")
    x = _solve(S, np.ones(S.shape[0]), "mean-variance portfolio")  # Σ⁻¹1
    y = _solve(S, m, "mean-variance portfolio")  # Σ⁻¹μ
    A, B, C = float(y.sum()), float(m @ y), float(x.sum())
    if not np.isfinite(C) or C <= 0.0:
        raise PortfolioInputError(
            "1ᵀΣ⁻¹1 is not positive; the mean-variance portfolio is not defined."
        )
    D = max(B * C - A * A, 0.0)  # clip a tiny negative value caused by rounding
    return MeanVarianceFamily(w_gmvp=x / C, tilt=y - (A / C) * x, A=A, B=B, C=C, D=D)


def mean_variance_weights(mu, Sigma, lam: float) -> np.ndarray:
    """Mean-variance optimal weights for one risk aversion λ > 0 (they sum to 1)."""
    return mean_variance_family(mu, Sigma).weights(lam)


# --------------------------------------------------------------------------- #
# 3. Minimum-Norm Portfolio
# --------------------------------------------------------------------------- #
def min_norm_weights(B, k: int) -> np.ndarray:
    """Minimum-norm weights with unit exposure to factor k:  w = B(BᵀB)⁻¹e_k.

    Args:
        B: factor loadings, shape (N, K); row i is stock i's exposure to each factor.
        k: index of the target factor (0 ≤ k < K).

    Returns:
        The N weights; Bᵀw = e_k. They need not sum to 1 (there is no budget constraint).

    Raises:
        PortfolioInputError: B is malformed, has fewer stocks than factors, or collinear columns.
    """
    L = np.asarray(B, dtype=float)
    if L.ndim != 2 or L.shape[1] == 0:
        raise PortfolioInputError(f"B must be an N×K matrix, got shape {L.shape}.")
    n_stocks, n_factors = L.shape
    if not np.isfinite(L).all():
        raise PortfolioInputError("B contains non-finite values (NaN or inf).")
    if n_stocks < n_factors:
        raise PortfolioInputError(
            f"The Minimum-Norm portfolio needs at least as many stocks as factors: "
            f"{n_stocks} stock(s) for {n_factors} factors. Add stocks or use fewer factors."
        )
    if not 0 <= int(k) < n_factors:
        raise PortfolioInputError(f"Factor index k must be between 0 and {n_factors - 1}, got {k}.")

    gram = L.T @ L  # BᵀB (K×K)
    if float(np.linalg.cond(gram)) > _SINGULAR_CONDITION:
        raise PortfolioInputError(
            "The stocks' factor loadings are collinear, so no unique Minimum-Norm portfolio "
            "exists. Add stocks with different factor exposures."
        )
    e_k = np.zeros(n_factors)
    e_k[int(k)] = 1.0
    return L @ _solve(gram, e_k, "Minimum-Norm portfolio")  # B·(BᵀB)⁻¹e_k
