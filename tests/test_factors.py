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


@pytest.mark.parametrize(("model", "first_day"), [("ff3", "1926-07-01"), ("ff5", "1963-07-01")])
def test_factor_files_parse_into_decimals(model, first_day):
    table = load_factors(model)
    assert list(table.columns) == [*FACTOR_MODELS[model], "RF"]
    assert table.index[0] == pd.Timestamp(first_day)
    assert table.index[-1] == pd.Timestamp("2026-08-31")
    assert table.notna().all().all()
    # Values are decimals, not percent: daily factor moves are well below 25%.
    assert table.abs().max().max() < 0.25
    assert table["RF"].between(-0.001, 0.002).all()


def test_first_row_matches_the_file():
    first = load_factors("ff3").iloc[0]  # 19260701, 0.09, -0.23, -0.28, 0.01 (percent)
    assert np.allclose(first.to_numpy(), [0.0009, -0.0023, -0.0028, 0.0001])


def synthetic_returns(model: str, B: np.ndarray, start: str, end: str, seed: int = 0):
    """Returns generated exactly by the factor model: r = RF + α + B·f + small noise."""
    factors = load_factors(model).loc[start:end]
    rng = np.random.default_rng(seed)
    names = list(FACTOR_MODELS[model])
    noise = rng.normal(0.0, 0.002, size=(len(factors), B.shape[0]))
    values = factors[["RF"]].to_numpy() + 0.0001 + factors[names].to_numpy() @ B.T + noise
    return pd.DataFrame(values, index=factors.index, columns=[f"S{i}" for i in range(len(B))])


@pytest.mark.parametrize("model", ["ff3", "ff5"])
def test_regressions_recover_known_loadings(model):
    rng = np.random.default_rng(3)
    true_B = rng.uniform(-0.5, 1.5, size=(6, len(FACTOR_MODELS[model])))
    returns = synthetic_returns(model, true_B, "2019-01-02", "2024-12-31")
    loadings, notices = estimate_factor_loadings(returns, model)
    assert notices == []
    assert loadings.B.shape == true_B.shape
    assert np.allclose(loadings.B, true_B, atol=0.03)
    assert np.allclose(loadings.alpha, 0.0001, atol=2e-4)
    assert (loadings.r_squared > 0.8).all()
    assert (np.abs(loadings.t_stats) > 3).mean() > 0.9  # clearly non-zero loadings are detected


def test_tickers_named_like_factor_columns_are_handled():
    """RF (Regions Financial) and CMA (Comerica) are real tickers that share factor names."""
    returns = synthetic_returns("ff5", np.full((3, 5), 0.5), "2022-01-03", "2023-12-29")
    returns.columns = ["RF", "CMA", "SMB"]
    loadings, _ = estimate_factor_loadings(returns, "ff5")
    assert loadings.tickers == ["RF", "CMA", "SMB"]
    assert np.isfinite(loadings.B).all()


def test_a_sample_past_the_factor_data_gets_a_notice():
    returns = synthetic_returns("ff3", np.ones((3, 3)), "2025-06-02", "2026-08-31")
    extra_days = pd.bdate_range("2026-09-01", periods=20)
    extra = pd.DataFrame(0.001, index=extra_days, columns=returns.columns)
    _, notices = estimate_factor_loadings(pd.concat([returns, extra]), "ff3")
    assert [n.code for n in notices] == ["factors_end_early"]


def test_too_little_overlap_with_the_factor_data_raises():
    days = pd.bdate_range("2026-09-01", periods=80)
    returns = pd.DataFrame(0.001, index=days, columns=["AAA", "BBB"])
    with pytest.raises(PortfolioInputError, match="overlap with the Fama-French data"):
        estimate_factor_loadings(returns, "ff3")


def test_unknown_model_is_rejected():
    with pytest.raises(PortfolioInputError, match="Unknown factor model"):
        load_factors("ff4")
