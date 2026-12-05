"""portfolio: the library behind the Streamlit app.

Every function behaves exactly like its counterpart in notebooks 02 to 05 (the parity tests in tests/ check this).
Import it as ``portfolio`` with ``src/`` on ``sys.path``; never as ``src.portfolio``.
"""
from .backtest import (BENCHMARK, METHODS, backtest_summary, growth_drawdown, growth_path, in_sample_summary,
                       min_norm_backtest, min_norm_backtest_inputs, perf_stats, predicted_vs_realised,
                       rebalance_schedule, rolling_backtest, stock_backtest, tracking_attribution, window_weights)
from .data import (CACHE_PATH, CACHE_TOLERANCE_DAYS, DATA_DIR, MIN_TRADING_DAYS, clean_tickers, covers,
                   download_close, last_prices, load_log_returns, load_returns, log_returns, price_coverage, read_cache,
                   to_naive_dates)
from .factors import (FACTOR_NAMES, FF5_COLUMNS, FF5_FILE, align_with_factors, check_factor_coverage,
                      estimate_loadings, factor_inputs, load_ff5)
from .gmvp import ILL_CONDITIONED, gmvp_weights, volatility_comparison
from .mean_variance import (efficient_frontier, lambda_for_target_return, lambda_for_target_vol, lambda_grid,
                            mean_variance_weights, tangency_weights, weights_path)
from .metrics import (TRADING_DAYS, allocate_shares, annualised_stats, asset_stats, correlation_matrix, equal_weights,
                      estimate_moments, exposure, portfolio_returns, risk_contributions, tracking_stats)
from .min_norm import (achieved_exposures, intercept_decomposition, log_growth, minimum_norm_weights, unit_vector,
                       weightage_table)

__all__ = [
    "METHODS", "growth_path", "perf_stats", "rebalance_schedule", "rolling_backtest", "window_weights",
    "BENCHMARK", "backtest_summary", "growth_drawdown", "in_sample_summary", "min_norm_backtest",
    "min_norm_backtest_inputs", "predicted_vs_realised", "stock_backtest", "tracking_attribution",
    "CACHE_PATH", "CACHE_TOLERANCE_DAYS", "DATA_DIR", "MIN_TRADING_DAYS", "clean_tickers", "covers",
    "download_close", "last_prices", "load_log_returns", "load_returns", "log_returns", "price_coverage", "read_cache",
    "to_naive_dates",
    "FACTOR_NAMES", "FF5_COLUMNS", "FF5_FILE", "align_with_factors", "check_factor_coverage", "estimate_loadings",
    "factor_inputs", "load_ff5",
    "ILL_CONDITIONED", "gmvp_weights", "volatility_comparison",
    "efficient_frontier", "lambda_for_target_return", "lambda_for_target_vol", "lambda_grid", "mean_variance_weights",
    "tangency_weights", "weights_path",
    "TRADING_DAYS", "allocate_shares", "annualised_stats", "asset_stats", "correlation_matrix", "equal_weights",
    "estimate_moments", "exposure",
    "portfolio_returns", "risk_contributions", "tracking_stats",
    "achieved_exposures", "intercept_decomposition", "log_growth", "minimum_norm_weights", "unit_vector", "weightage_table",
]
