"""Fama-French factors, excess returns and factor loadings.

Copied from notebook 04 (Part 1, step 1e, and the estimation-functions cell); identical behaviour and messages.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .data import DATA_DIR


FF_FILES = {"FF5": "F-F_Research_Data_5_Factors_2x3_daily.csv", "FF3": "F-F_Research_Data_Factors_daily.csv"}

_DATE8 = re.compile(r"^\d{8}$")

def _is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def load_ff_factors(model, data_dir=None):
    """Daily Fama-French factors and the risk-free rate from data/, in decimal units.

    Args:
        model: "FF5" or "FF3" (each model reads only its own file).
        data_dir: folder with the factor files; None means the module's DATA_DIR.

    Returns:
        (factors, rf): factors is a DataFrame (dates x factor names, RF excluded); rf is a Series (same dates).

    Raises:
        ValueError: unknown model, no header row followed by YYYYMMDD data, or no RF column.
    """
    if model not in FF_FILES:
        raise ValueError(f"Unknown factor model {model!r}; choose one of {sorted(FF_FILES)}.")
    path = Path(DATA_DIR if data_dir is None else data_dir) / FF_FILES[model]
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    fields = [[f.strip() for f in line.split(",")] for line in lines]

    # 1. header row: all fields after the first are names, and the next line starts with an 8-digit date
    header = next((i for i in range(len(fields) - 1)
                   if len(fields[i]) >= 3 and all(f and not _is_number(f) for f in fields[i][1:])
                   and _DATE8.match(fields[i + 1][0])), None)
    if header is None:
        raise ValueError(f"{path.name}: no header row followed by YYYYMMDD data was found.")
    cols = fields[header][1:]

    # 2. the contiguous block of date rows (stops at the first non-date line, e.g. the copyright footer)
    rows = []
    for f in fields[header + 1:]:
        if not _DATE8.match(f[0]):
            break
        rows.append(f)
    assert all(len(r) == len(cols) + 1 for r in rows), f"{path.name}: ragged data rows"

    # 3. parse dates and numbers, percent -> decimal
    df = pd.DataFrame([r[1:] for r in rows], columns=cols,
                      index=pd.DatetimeIndex(pd.to_datetime([r[0] for r in rows], format="%Y%m%d"), name="Date"))
    df = df.apply(pd.to_numeric, errors="coerce") / 100.0

    # 4. checks, then factors and RF separately
    assert not df.isna().any().any(), f"{path.name}: non-numeric values in the data block"
    assert df.index.is_monotonic_increasing and df.index.is_unique
    if "RF" not in df.columns:
        raise ValueError(f"{path.name}: no RF column.")
    return df.drop(columns="RF"), df["RF"]


def check_factor_coverage(start, end, factors):
    """Raise ValueError if [start, end] is not inside the factor data's date range."""
    s, e = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    first, last = factors.index[0], factors.index[-1]
    if s < first or e > last:
        raise ValueError(f"The requested period {s.date()} to {e.date()} is outside the factor data "
                         f"({first.date()} to {last.date()}); choose START and END inside that range.")


def excess_returns(returns, rf):
    """Stock returns minus the risk-free rate, on the dates where both exist (inner join)."""
    common = returns.index.intersection(rf.index)
    n_drop = len(returns.index) - len(common)
    if n_drop:
        warnings.warn(f"{n_drop} stock-return dates have no factor data and were dropped.", stacklevel=2)
    ex = returns.loc[common].sub(rf.loc[common], axis=0)
    assert ex.index.equals(common) and not ex.isna().any().any()
    return ex


def estimate_loadings(excess, factors, add_intercept=True):
    """OLS of each stock's excess return on the factors (one lstsq call for all stocks).

    Args:
        excess: daily excess returns, dates x stocks.
        factors: daily factor returns on exactly the same dates, dates x factors (RF excluded).
        add_intercept: include an intercept (alpha) in each regression.

    Returns:
        (B, alpha, r2, resid): B is a DataFrame factors x stocks; alpha and r2 are Series per stock;
        resid is a DataFrame dates x stocks.
    """
    if not excess.index.equals(factors.index):
        raise ValueError("excess returns and factors must have exactly the same dates.")
    Y, Xf = excess.to_numpy(float), factors.to_numpy(float)
    X = np.column_stack([np.ones(len(Xf)), Xf]) if add_intercept else Xf
    if len(X) <= X.shape[1]:
        raise ValueError(f"{len(X)} days is not enough to estimate {X.shape[1]} coefficients per stock.")
    coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
    resid = Y - X @ coef
    B_ = pd.DataFrame(coef[1:] if add_intercept else coef, index=factors.columns, columns=excess.columns)
    alpha = pd.Series(coef[0] if add_intercept else np.zeros(Y.shape[1]), index=excess.columns, name="alpha")
    r2 = pd.Series(1 - (resid ** 2).sum(axis=0) / ((Y - Y.mean(axis=0)) ** 2).sum(axis=0), index=excess.columns,
                   name="R^2")
    return B_, alpha, r2, pd.DataFrame(resid, index=excess.index, columns=excess.columns)


def factor_inputs(returns, model="FF5", data_dir=None):
    """Factor returns, RF and excess returns aligned with `returns`, as in the notebooks' step 1f.

    Args:
        returns: daily simple returns, dates x stocks.
        model: "FF5" or "FF3".
        data_dir: folder with the factor files; None means the module's DATA_DIR.

    Returns:
        (F, rf, excess): factor returns (dates x factors), the risk-free rate and the excess returns, all on the
        dates present in both the returns and the factor data. Coverage is NOT checked here: call
        check_factor_coverage first if the dates may lie outside the factor data.
    """
    factors_all, rf_all = load_ff_factors(model, data_dir)
    excess = excess_returns(returns, rf_all)
    return factors_all.loc[excess.index], rf_all.loc[excess.index], excess
