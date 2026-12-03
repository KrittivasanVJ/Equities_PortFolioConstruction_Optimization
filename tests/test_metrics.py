"""Risk and performance measures, and the efficient frontier helpers."""

from __future__ import annotations

import numpy as np
import pytest

from portfolio_lib import (
    estimate_moments,
    frontier_points,
    gmvp_weights,
    historical_var_es,
    max_drawdown,
    mean_variance_family,
    portfolio_metrics,
    random_portfolios,
    risk_aversion_grid,
    risk_contributions,
)


def test_var_and_es_follow_the_lecture_definitions():
    # Losses 1..100 (as returns -1%..-100%): the 95% quantile and the mean beyond it.
    daily = -np.arange(1, 101) / 100
    var, es = historical_var_es(daily, 0.95)
    assert var == pytest.approx(np.quantile(np.arange(1, 101) / 100, 0.95))
    assert es == pytest.approx(np.mean(np.arange(1, 101)[np.arange(1, 101) / 100 >= var]) / 100)
    assert es >= var


def test_max_drawdown_of_a_simple_path():
    # $1 -> 1.2 -> 0.9 -> 1.0: the worst fall is from 1.2 to 0.9, i.e. 25%.
    daily = np.array([0.2, 0.9 / 1.2 - 1, 1.0 / 0.9 - 1])
    assert max_drawdown(daily) == pytest.approx(0.25)
    assert max_drawdown(np.array([0.01, 0.02])) == 0.0


def test_risk_contributions_sum_to_one_and_equal_the_gmvp_weights(prices):
    returns = prices.pct_change(fill_method=None).dropna()
    _, Sigma = estimate_moments(returns)
    w = gmvp_weights(Sigma)
    contributions = risk_contributions(w, Sigma)
    assert contributions.sum() == pytest.approx(1.0)
    assert np.allclose(contributions, w, atol=1e-10)  # for the GMVP, RC_i = w_i


def test_portfolio_metrics_are_annualised_consistently(prices):
    returns = prices.pct_change(fill_method=None).dropna()
    mu, Sigma = estimate_moments(returns)
    w = np.full(len(mu), 1 / len(mu))
    rf = 0.0001
    m = portfolio_metrics(w, returns, mu, Sigma, rf_daily=rf)
    daily = returns.to_numpy() @ w
    assert m.expected_return == pytest.approx(daily.mean() * 252)
    assert m.volatility == pytest.approx(daily.std(ddof=1) * np.sqrt(252))
    assert m.sharpe_ratio == pytest.approx((daily.mean() - rf) / daily.std(ddof=1) * np.sqrt(252))
    assert (m.gross_leverage, m.net_exposure, m.short_positions) == (
        pytest.approx(1.0),
        pytest.approx(1.0),
        0,
    )


def test_risk_aversion_grid_is_log_spaced_and_inclusive():
    grid = risk_aversion_grid(1.0, 1e4, per_decade=20)
    assert len(grid) == 81 and grid[0] == pytest.approx(1.0) and grid[-1] == pytest.approx(1e4)
    assert np.allclose(np.diff(np.log10(grid)), 0.05)


def test_frontier_dominates_random_portfolios(prices):
    returns = prices.pct_change(fill_method=None).dropna()
    mu, Sigma = estimate_moments(returns)
    family = mean_variance_family(mu, Sigma)
    rand_mean, rand_var = random_portfolios(mu, Sigma, count=500, seed=0)
    # The frontier's variance at each random portfolio's return is never higher:
    #   var(m) = (C·m² − 2A·m + B) / D
    frontier_var = (family.C * rand_mean**2 - 2 * family.A * rand_mean + family.B) / family.D
    assert (frontier_var <= rand_var * (1 + 1e-9)).all()
    means, variances = frontier_points(family, risk_aversion_grid())
    assert (np.diff(means) < 0).all() and (np.diff(variances) < 0).all()  # more λ, less of both


def test_frontier_points_lie_on_the_analytic_frontier(prices):
    returns = prices.pct_change(fill_method=None).dropna()
    family = mean_variance_family(*estimate_moments(returns))
    means, variances = frontier_points(family, np.array([1.0, 3.0, 30.0]))
    analytic = (family.C * means**2 - 2 * family.A * means + family.B) / family.D
    assert np.allclose(variances, analytic, rtol=1e-8)
