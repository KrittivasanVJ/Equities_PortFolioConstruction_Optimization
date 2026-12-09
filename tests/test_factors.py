"""Fama-French data files and the factor-loading regressions."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from portfolio_lib import (
    FACTOR_MODELS,
    PortfolioInputError,
    estimate_factor_loadings,
    load_factors,
)


def test_the_five_factor_file_parses_into_decimals():
    table = load_factors("ff5")
    assert list(table.columns) == [*FACTOR_MODELS["ff5"], "RF"]
    assert table.index[0] == pd.Timestamp("1963-07-01")
    assert table.index[-1] == pd.Timestamp("2026-08-31")
    assert table.notna().all().all()
    # Values are decimals, not percent: daily factor moves are well below 25%.
    assert table.abs().max().max() < 0.25
    assert table["RF"].between(-0.001, 0.002).all()


def test_first_row_matches_the_file():
    first = load_factors("ff5").iloc[0]  # 19630701, -0.67, 0, -0.33, -0.01, 0.16, 0.01 (percent)
    assert np.allclose(first.to_numpy(), [-0.0067, 0.0, -0.0033, -0.0001, 0.0016, 0.0001])


def test_only_the_five_factor_model_is_offered():
    """FF5 only, as the professor asked."""
    assert list(FACTOR_MODELS) == ["ff5"]
    with pytest.raises(PortfolioInputError, match="Unknown factor model"):
        load_factors("ff3")


def synthetic_returns(B: np.ndarray, start: str, end: str, seed: int = 0):
    """Simple returns whose log returns follow the five-factor model exactly:

    ln(1 + r) = α + fᵀB + small noise,   with B of shape (5 factors, N stocks).
    """
    factors = load_factors("ff5").loc[start:end]
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 0.002, size=(len(factors), B.shape[1]))
    log_returns = 0.0001 + factors[list(FACTOR_MODELS["ff5"])].to_numpy() @ B + noise
    return pd.DataFrame(
        np.expm1(log_returns), index=factors.index, columns=[f"S{i}" for i in range(B.shape[1])]
    )


def test_regressions_recover_known_loadings():
    rng = np.random.default_rng(3)
    true_B = rng.uniform(-0.5, 1.5, size=(5, 6))  # factors × stocks
    returns = synthetic_returns(true_B, "2019-01-02", "2024-12-31")
    loadings, notices = estimate_factor_loadings(returns)
    assert notices == []
    assert loadings.B.shape == true_B.shape
    assert np.allclose(loadings.B, true_B, atol=0.03)
    assert np.allclose(loadings.alpha, 0.0001, atol=2e-4)
    assert (loadings.r_squared > 0.8).all()
    assert (np.abs(loadings.t_stats) > 3).mean() > 0.9  # clearly non-zero loadings are detected


def test_the_regression_is_the_professors():
    """Raw log returns ln(1 + r), RF not subtracted, on [1, five factors]; B = rows 1… of the
    coefficients, so row k of B is factor k."""
    rng = np.random.default_rng(5)
    returns = synthetic_returns(rng.uniform(0, 1.5, size=(5, 6)), "2021-01-04", "2023-12-29")
    loadings, _ = estimate_factor_loadings(returns)

    factors = load_factors("ff5").loc[returns.index]
    Y = np.log1p(returns.to_numpy())
    X = np.column_stack([np.ones(len(factors)), factors[list(FACTOR_MODELS["ff5"])].to_numpy()])
    coef = np.linalg.lstsq(X, Y, rcond=None)[0]
    assert np.allclose(loadings.B, coef[1:], rtol=0, atol=1e-12)
    assert np.allclose(loadings.alpha, coef[0], rtol=0, atol=1e-14)
    assert np.allclose(loadings.log_returns.to_numpy(), Y, rtol=0, atol=1e-15)


def test_linearly_dependent_factor_returns_are_rejected():
    days = pd.bdate_range("2023-01-02", periods=120)
    returns = pd.DataFrame(
        np.random.default_rng(0).normal(0, 0.01, (120, 6)), index=days, columns=list("ABCDEF")
    )
    constant = pd.DataFrame(
        {"Mkt-RF": 0.001, "SMB": 0.002, "HML": 0.0, "RMW": 0.0, "CMA": 0.0, "RF": 0.0001},
        index=days,
    )
    with pytest.raises(PortfolioInputError, match="linearly dependent"):
        estimate_factor_loadings(returns, factors=constant)


def test_tickers_named_like_factor_columns_are_handled():
    """RF (Regions Financial) and CMA (Comerica) are real tickers that share factor names."""
    returns = synthetic_returns(np.full((5, 6), 0.5), "2022-01-03", "2023-12-29")
    returns.columns = ["RF", "CMA", "SMB", "AAA", "BBB", "CCC"]
    loadings, _ = estimate_factor_loadings(returns)
    assert loadings.tickers == ["RF", "CMA", "SMB", "AAA", "BBB", "CCC"]
    assert np.isfinite(loadings.B).all()


def test_a_sample_past_the_factor_data_gets_a_notice():
    returns = synthetic_returns(np.ones((5, 6)), "2025-06-02", "2026-08-31")
    extra_days = pd.bdate_range("2026-09-01", periods=20)
    extra = pd.DataFrame(0.001, index=extra_days, columns=returns.columns)
    _, notices = estimate_factor_loadings(pd.concat([returns, extra]))
    assert [n.code for n in notices] == ["factors_end_early"]


def test_too_little_overlap_with_the_factor_data_raises():
    days = pd.bdate_range("2026-09-01", periods=80)
    returns = pd.DataFrame(0.001, index=days, columns=["AAA", "BBB"])
    with pytest.raises(PortfolioInputError, match="overlap with the Fama-French data"):
        estimate_factor_loadings(returns)


def test_unknown_model_is_rejected():
    with pytest.raises(PortfolioInputError, match="Unknown factor model"):
        load_factors("ff4")
