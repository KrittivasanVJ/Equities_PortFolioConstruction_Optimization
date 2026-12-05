"""Fama-French five-factor data and factor loadings for the minimum-norm portfolio.

Copied from notebook 04 (step 1e and the estimation-functions cell): ``load_ff5``, ``check_factor_coverage``,
``align_with_factors`` and ``estimate_loadings`` are identical to the notebook's. The conventions (notebook 04,
"Conventions"): raw daily LOG returns regressed with an intercept on the five factors Mkt-RF, SMB, HML, RMW, CMA, all
in decimals; RF is not a regressor and is not subtracted; it is used only for the cash remainder. FF5 only.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .data import DATA_DIR

FF5_FILE = "F-F_Research_Data_5_Factors_2x3_daily.csv"
FF5_COLUMNS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]
FACTOR_NAMES = FF5_COLUMNS[:5]
_DATE8 = re.compile(r"^\d{8}$")


def _is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def load_ff5(data_dir=None):
    """The daily Fama-French five-factor file from data/, all six columns, in decimal units.

    Args:
        data_dir: folder with the factor file; None means the notebook's DATA_DIR.

    Returns:
        pd.DataFrame: dates x [Mkt-RF, SMB, HML, RMW, CMA, RF] (the file is in percent; divided by 100).

    Raises:
        ValueError: no header row followed by YYYYMMDD data, or columns other than the six expected.
    """
    path = Path(DATA_DIR if data_dir is None else data_dir) / FF5_FILE
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    fields = [[f.strip() for f in line.split(",")] for line in lines]

    # 1. header row: all fields after the first are names, and the next line starts with an 8-digit date
    header = next((i for i in range(len(fields) - 1)
                   if len(fields[i]) >= 3 and all(f and not _is_number(f) for f in fields[i][1:])
                   and _DATE8.match(fields[i + 1][0])), None)
    if header is None:
        raise ValueError(f"{path.name}: no header row followed by YYYYMMDD data was found.")
    cols = fields[header][1:]

    # 2. the contiguous block of date rows (stops at the first non-date line)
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

    # 4. checks: no missing values, and exactly the six expected columns
    assert not df.isna().any().any(), f"{path.name}: non-numeric values in the data block"
    assert df.index.is_monotonic_increasing and df.index.is_unique
    if list(df.columns) != FF5_COLUMNS:
        raise ValueError(f"{path.name}: expected the columns {FF5_COLUMNS}, got {list(df.columns)}.")
    return df


def check_factor_coverage(start, end, factors):
    """Raise ValueError if [start, end] is not inside the factor data's date range."""
    s, e = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    first, last = factors.index[0], factors.index[-1]
    if s < first or e > last:
        raise ValueError(f"The requested period {s.date()} to {e.date()} is outside the factor data "
                         f"({first.date()} to {last.date()}); choose START and END inside that range.")


def align_with_factors(returns, factors):
    """Returns and factors on the dates present in both (inner join); warns if return dates are dropped."""
    common = returns.index.intersection(factors.index)
    n_drop = len(returns.index) - len(common)
    if n_drop:
        warnings.warn(f"{n_drop} stock-return dates have no factor data and were dropped.", stacklevel=2)
    return returns.loc[common], factors.loc[common]


def estimate_loadings(returns, factors, add_intercept=True):
    """OLS of each stock's daily return on the regressors (one lstsq call for all stocks).

    Args:
        returns: daily stock returns (here: log returns), dates x stocks.
        factors: daily factor returns on exactly the same dates, dates x factors (here: the five FF5 factors).
        add_intercept: include an intercept (alpha) in each regression.

    Returns:
        (B, alpha, r2, resid): B is a DataFrame regressors x stocks; alpha and r2 are Series per stock;
        resid is a DataFrame dates x stocks.

    Raises:
        ValueError: different dates, too few days, or linearly dependent regressors (e.g. RF constant in the window).
    """
    if not returns.index.equals(factors.index):
        raise ValueError("returns and factors must have exactly the same dates.")
    Y, Xf = returns.to_numpy(float), factors.to_numpy(float)
    X = np.column_stack([np.ones(len(Xf)), Xf]) if add_intercept else Xf
    if len(X) <= X.shape[1]:
        raise ValueError(f"{len(X)} days is not enough to estimate {X.shape[1]} coefficients per stock.")
    rank_X = int(np.linalg.matrix_rank(X))
    if rank_X < X.shape[1]:
        constant = [c for c in factors.columns if factors[c].nunique() == 1]
        hint = (f" {constant} take a single value on these dates, so their loadings cannot be separated from the "
                f"intercept." if constant else "")
        raise ValueError(f"The regressors are linearly dependent on these {len(X)} dates (rank {rank_X} < "
                         f"{X.shape[1]} columns including the intercept), so the loadings are not identified.{hint}")
    coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
    resid = Y - X @ coef
    B_ = pd.DataFrame(coef[1:] if add_intercept else coef, index=factors.columns, columns=returns.columns)
    alpha = pd.Series(coef[0] if add_intercept else np.zeros(Y.shape[1]), index=returns.columns, name="alpha")
    r2 = pd.Series(1 - (resid ** 2).sum(axis=0) / ((Y - Y.mean(axis=0)) ** 2).sum(axis=0), index=returns.columns,
                   name="R^2")
    return B_, alpha, r2, pd.DataFrame(resid, index=returns.index, columns=returns.columns)


def factor_inputs(log_returns, data_dir=None):
    """The five factors, RF and the log returns on the dates present in both (notebook 04, step 1f).

    Args:
        log_returns: daily log returns of the stocks, dates x stocks (see data.load_log_returns).
        data_dir: folder with the factor file; None means the module's DATA_DIR.

    Returns:
        (F, rf, L): the five factors (dates x factors), RF (only for the cash remainder) and the log returns, all on
        the common dates. Coverage is NOT checked here: call check_factor_coverage first if the dates may lie
        outside the factor data.
    """
    L, X = align_with_factors(log_returns, load_ff5(data_dir))
    return X[FACTOR_NAMES], X["RF"], L
