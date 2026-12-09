"""Project-wide constants: defaults, conventions and file locations.

Every module reads its settings from here so that a convention (for example the
number of trading days per year) is defined exactly once.
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------- #
# Defaults shown when a user opens the application
# --------------------------------------------------------------------------- #
DEFAULT_TICKERS: list[str] = ["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]
DEFAULT_START = "2021-01-01"
DEFAULT_END = "2025-12-31"
DEFAULT_RISK_AVERSION = 10.0  # λ for the mean-variance portfolio when the page first loads
DEFAULT_FACTOR_MODEL = "ff5"  # Fama-French five-factor model (the only one, as the professor asked)

# --------------------------------------------------------------------------- #
# Conventions
# --------------------------------------------------------------------------- #
# Everything is computed on DAILY data; annualise only for display
# (mean × 252, volatility × √252).
TRADING_DAYS = 252

# Sample-size guards (see returns.py).
MIN_TICKERS = 2  # a single stock leaves nothing to optimise
MIN_TRADING_DAYS = 60  # fewer daily returns give unreliable estimates

# A cached price column "covers" a request if its first/last price is within this many
# calendar days of the requested start/end (absorbs weekends and market holidays).
CACHE_TOLERANCE_DAYS = 4

# Above this condition number a linear solve loses ~10 of the 16 digits of double
# precision, so the weights become very sensitive to noise in the inputs.
ILL_CONDITIONED_THRESHOLD = 1e10

# Confidence level for the historical Value-at-Risk and Expected Shortfall.
VAR_CONFIDENCE = 0.95

# --------------------------------------------------------------------------- #
# File locations
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Deployments may keep the data elsewhere (the Docker image sets PORTFOLIO_DATA_DIR=/app/data).
DATA_DIR = Path(os.environ.get("PORTFOLIO_DATA_DIR", PROJECT_ROOT / "data"))
DEFAULT_CACHE_PATH = DATA_DIR / "prices.csv"  # notebook price cache (git-ignored)
FACTOR_DATA_DIR = DATA_DIR / "factors"  # Kenneth French data library files
