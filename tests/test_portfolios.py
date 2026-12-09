"""The three portfolio methods: closed forms, optimality conditions and cross-checks.

scipy.optimize is used ONLY to cross-check the closed-form solutions (as in the notebooks).
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy.optimize import minimize

from portfolio_lib import (
    PortfolioInputError,
    estimate_moments,
    gmvp_weights,
    mean_variance_family,
    mean_variance_weights,
    min_norm_weights,
)


@pytest.fixture
def moments(prices):
    return estimate_moments(prices.pct_change(fill_method=None).dropna())


@pytest.fixture
def loadings():
    """B for 3 factors × 6 stocks (row k = factor k, as the professor writes it)."""
    rng = np.random.default_rng(7)
    market = rng.uniform(0.6, 1.4, size=(1, 6))
    style = rng.normal(0.0, 0.5, size=(2, 6))
    return np.vstack([market, style])


# --------------------------------------------------------------------------- #
# Global Minimum-Variance Portfolio
# --------------------------------------------------------------------------- #
def test_gmvp_is_fully_invested_with_equal_marginal_risk(moments):
    _, Sigma = moments
    w = gmvp_weights(Sigma)
    assert np.isclose(w.sum(), 1.0, rtol=0, atol=1e-12)
    marginal = Sigma @ w  # first-order condition: Σw = γ1
    assert np.allclose(marginal, marginal[0], rtol=1e-9, atol=0)


def test_gmvp_matches_a_numerical_optimiser(moments):
    _, Sigma = moments
    S = 252 * Sigma  # annualised only to give the optimiser O(1) values
    n = len(S)
    result = minimize(
        lambda x: x @ S @ x,
        np.full(n, 1 / n),
        jac=lambda x: 2 * S @ x,
        constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
        method="SLSQP",
        options={"ftol": 1e-15, "maxiter": 1000},
    )
    assert result.success
    assert np.allclose(gmvp_weights(Sigma), result.x, atol=1e-6)


def test_no_fully_invested_portfolio_has_lower_variance(moments):
    _, Sigma = moments
    w = gmvp_weights(Sigma)
    rng = np.random.default_rng(0)
    others = 1 / len(w) + rng.normal(0, 0.3, size=(2000, len(w)))
    others -= others.mean(axis=1, keepdims=True) - 1 / len(w)  # every row sums to 1
    variances = np.einsum("ij,jk,ik->i", others, Sigma, others)
    assert (w @ Sigma @ w <= variances + 1e-18).all()


# --------------------------------------------------------------------------- #
# Mean-Variance Optimal Portfolio
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lam", [0.5, 1.0, 2.0, 10.0, 250.0])
def test_mean_variance_budget_and_first_order_condition(moments, lam):
    mu, Sigma = moments
    family = mean_variance_family(mu, Sigma)
    w = family.weights(lam)
    assert np.isclose(w.sum(), 1.0, rtol=0, atol=1e-12)
    # μ − λΣw = γ1 with γ = (A − λ)/C
    assert np.allclose(mu - lam * Sigma @ w, family.gamma(lam), rtol=1e-8, atol=1e-14)


def test_mean_variance_matches_the_guideline_form_and_an_optimiser(moments):
    mu, Sigma = moments
    lam = 8.0
    ones = np.ones(len(mu))
    A = ones @ np.linalg.solve(Sigma, mu)
    C = ones @ np.linalg.solve(Sigma, ones)
    gamma = (A - lam) / C
    closed_form = np.linalg.solve(Sigma, mu - gamma * ones) / lam  # w = (1/λ)Σ⁻¹(μ − γ1)
    assert np.allclose(mean_variance_weights(mu, Sigma, lam), closed_form, rtol=1e-10)

    m, S = 252 * mu, 252 * Sigma
    result = minimize(
        lambda x: -(x @ m - lam / 2 * x @ S @ x),
        ones / len(mu),
        jac=lambda x: -(m - lam * S @ x),
        constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
        method="SLSQP",
        options={"ftol": 1e-15, "maxiter": 1000},
    )
    assert result.success
    assert np.allclose(closed_form, result.x, atol=1e-5)


def test_the_guidelines_printed_gamma_breaks_the_budget(moments):
    """Erratum: γ = ((1/λ)A − 1)/C (as printed) sums to 1 only at λ = 1."""
    mu, Sigma = moments
    ones = np.ones(len(mu))
    A = ones @ np.linalg.solve(Sigma, mu)
    C = ones @ np.linalg.solve(Sigma, ones)
    for lam in (2.0, 5.0, 10.0):
        printed = ((1 / lam) * A - 1) / C
        w = np.linalg.solve(Sigma, mu - printed * ones) / lam
        assert abs(w.sum() - 1.0) > 1e-3


def test_mean_variance_decomposes_into_gmvp_plus_tilt(moments):
    mu, Sigma = moments
    family = mean_variance_family(mu, Sigma)
    assert np.isclose(family.tilt.sum(), 0.0, atol=1e-9)  # the tilt costs nothing
    assert np.allclose(family.w_gmvp, gmvp_weights(Sigma), rtol=1e-12)
    assert np.allclose(family.weights(1e9), family.w_gmvp, atol=1e-8)  # λ → ∞ gives the GMVP


def test_frontier_formulas_match_direct_computation(moments):
    mu, Sigma = moments
    family = mean_variance_family(mu, Sigma)
    for lam in (1.0, 5.0, 50.0):
        w = family.weights(lam)
        assert np.isclose(family.expected_return(lam), w @ mu, rtol=1e-10)
        assert np.isclose(family.variance(lam), w @ Sigma @ w, rtol=1e-8)


@pytest.mark.parametrize("bad", [0, -1, float("inf"), float("nan"), "abc"])
def test_risk_aversion_must_be_positive_and_finite(moments, bad):
    mu, Sigma = moments
    with pytest.raises(PortfolioInputError, match="lambda"):
        mean_variance_weights(mu, Sigma, bad)


# --------------------------------------------------------------------------- #
# Minimum-Norm Portfolio
# --------------------------------------------------------------------------- #
def test_min_norm_hits_the_target_exposure_exactly(loadings):
    for k in range(loadings.shape[0]):
        w = min_norm_weights(loadings, k)
        target = np.zeros(loadings.shape[0])
        target[k] = 1.0
        assert np.allclose(loadings @ w, target, atol=1e-12)  # Bw = e_k


def test_min_norm_matches_the_professors_formula(loadings):
    """w = Bᵀ(BBᵀ)⁻¹e_k, with B written factors × stocks."""
    e_k = np.eye(loadings.shape[0])[1]
    expected = loadings.T @ np.linalg.inv(loadings @ loadings.T) @ e_k
    assert np.allclose(min_norm_weights(loadings, 1), expected, atol=1e-12)


def test_min_norm_is_the_smallest_feasible_portfolio(loadings):
    w = min_norm_weights(loadings, 0)
    # lstsq returns the minimum-norm solution of the underdetermined system Bw = e_k.
    reference, *_ = np.linalg.lstsq(loadings, np.eye(loadings.shape[0])[0], rcond=None)
    assert np.allclose(w, reference, atol=1e-12)
    # Adding anything from the null space of B keeps Bw = e_k but makes w longer.
    rng = np.random.default_rng(1)
    _, _, vt = np.linalg.svd(loadings)
    null_space = vt[loadings.shape[0] :]
    for _ in range(100):
        other = w + rng.normal(size=len(null_space)) @ null_space
        assert other @ other > w @ w


def test_the_guidelines_printed_min_norm_formula_does_not_conform(loadings):
    """Erratum: the printed Bᵀ(BᵀB)⁻¹e_k mixes two orientations of B, so it is undefined."""
    e_k = np.eye(loadings.shape[0])[0]
    with pytest.raises(ValueError):
        loadings.T @ np.linalg.solve(loadings.T @ loadings, e_k)  # (N×N) solve with a K-vector


def test_min_norm_needs_at_least_as_many_stocks_as_factors():
    with pytest.raises(PortfolioInputError, match="at least as many stocks as factors"):
        min_norm_weights(np.ones((3, 2)), 0)  # 3 factors, only 2 stocks


def test_min_norm_rejects_collinear_loadings():
    collinear = np.vstack([np.arange(1, 6), 2 * np.arange(1, 6), np.ones(5)])  # 3 factors × 5
    with pytest.raises(PortfolioInputError, match="collinear"):
        min_norm_weights(collinear, 0)


# --------------------------------------------------------------------------- #
# Input validation shared by GMVP and Mean-Variance
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("Sigma", "message"),
    [
        (np.ones((2, 3)), "square"),
        (np.eye(1), "at least 2 stocks"),
        (np.array([[1.0, np.nan], [np.nan, 1.0]]), "non-finite"),
        (np.array([[1.0, 0.5], [0.1, 1.0]]), "symmetric"),
        (np.array([[1.0, 1.0], [1.0, 1.0]]), "singular"),
        (np.zeros((2, 2)), "zero matrix"),
    ],
)
def test_invalid_covariance_matrices_are_rejected(Sigma, message):
    with pytest.raises(PortfolioInputError, match=message):
        gmvp_weights(Sigma)


# --------------------------------------------------------------------------- #
# The intermediate steps, and the checks' tolerances
# --------------------------------------------------------------------------- #
def test_gmvp_solution_exposes_its_steps():
    from portfolio_lib import gmvp_solution

    Sigma = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.16]])
    solution = gmvp_solution(Sigma)
    assert np.allclose(Sigma @ solution.raw, 1.0)
    assert np.isclose(solution.total, solution.raw.sum())
    assert np.allclose(solution.weights, solution.raw / solution.total)


def test_min_norm_rejects_a_factor_name_as_index():
    from portfolio_lib import PortfolioInputError, min_norm_solution

    B = np.random.default_rng(0).normal(size=(3, 5))  # 3 factors × 5 stocks
    with pytest.raises(PortfolioInputError, match="must be an integer"):
        min_norm_solution(B, "HML")


def test_mean_variance_optimality_check_passes_when_every_mean_is_zero():
    """With μ = 0 the optimum is the GMVP; the check must not fail on rounding alone."""
    from portfolio_api.analysis import _mean_variance_checks
    from portfolio_lib import mean_variance_family

    Sigma = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.16]]) / 252
    mu = np.zeros(3)
    family = mean_variance_family(mu, Sigma)
    for lam in (1.0, 10.0, 1e4):
        checks = _mean_variance_checks(family.weights(lam), lam, family, mu, Sigma)
        assert all(check.passed for check in checks[:2]), [c.detail for c in checks]
