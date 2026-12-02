"""Sidebar widgets, input validation and the app's own price cache.

Only the inputs that can trigger a download (tickers, dates) sit inside an st.form with a "Compute" button; the
portfolio switch, its settings, the capital and the share rounding sit outside the form and apply immediately to
the data already loaded.
"""
from __future__ import annotations

import os
import shutil
from datetime import date
from pathlib import Path

import streamlit as st

import portfolio as pf
from views import money

DEFAULT_TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]
DEFAULT_START, DEFAULT_END = date(2021, 1, 1), date(2025, 12, 31)
PORTFOLIOS = ["GMVP", "Mean-variance", "Minimum-norm"]
MV_MODES = ["Risk aversion (lambda)", "Target return", "Target risk"]
LAMBDA_STEPS = [0.5, 0.75, 1, 1.5, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750,
                1000, 2000, 5000, 10000]                       # log-like 1-2-5 grid, default 5
ENV_CACHE = "PORTFOLIO_APP_CACHE"


def app_cache_path(root):
    """The app's own price cache (gitignored), so the app never re-bases the notebooks' data/prices.csv.

    Seeded once, on first use, from data/prices.csv if it exists, otherwise from the committed
    data/seed_prices.csv (the 8 default tickers, 2021 to 2025), so a fresh clone shows the defaults without a
    download. The environment variable PORTFOLIO_APP_CACHE overrides the location (the tests use it).
    """
    root = Path(root)
    path = Path(os.environ.get(ENV_CACHE, root / "data" / "app_prices.csv"))
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        seed = root / "data" / "prices.csv"
        if not seed.exists():
            seed = root / "data" / "seed_prices.csv"
        shutil.copy(seed, path)
    return path


def _init_state():
    ss = st.session_state
    ss.setdefault("ticker_options", list(DEFAULT_TICKERS))
    ss.setdefault("ticker_select", list(DEFAULT_TICKERS))
    ss.setdefault("add_box", "")
    ss.setdefault("start_date", DEFAULT_START)
    ss.setdefault("end_date", DEFAULT_END)
    ss.setdefault("request", {"tickers": list(DEFAULT_TICKERS), "start": DEFAULT_START, "end": DEFAULT_END})


def _apply_form():
    """Compute callback: merge added tickers into the list, clear the box, and store the data request."""
    ss = st.session_state
    added = pf.clean_tickers([t for t in ss["add_box"].replace(";", ",").split(",")])
    selected = pf.clean_tickers(list(ss["ticker_select"]) + added)
    ss["ticker_options"] = pf.clean_tickers(list(ss["ticker_options"]) + added)
    ss["ticker_select"] = selected
    ss["add_box"] = ""
    ss["request"] = {"tickers": selected, "start": ss["start_date"], "end": ss["end_date"]}


def validate_request(request, today=None):
    """Problems with the data request that the app checks before calling the library (plain sentences)."""
    today = today or date.today()
    problems = []
    if len(request["tickers"]) < 2:
        problems.append("Select at least two tickers.")
    if request["start"] >= request["end"]:
        problems.append("The start date must be before the end date.")
    if request["end"] > today:
        problems.append("The end date cannot be in the future.")
    return problems


def sidebar(factor_names):
    """Draw the sidebar; returns the data request and the current settings.

    Args:
        factor_names: function model -> list of factor names (used for the minimum-norm target choice).
    """
    _init_state()
    sb = st.sidebar
    sb.header("Data")
    with sb.form("data_form"):
        st.multiselect("Tickers (click x to remove)", options=st.session_state["ticker_options"], key="ticker_select")
        st.text_input("Add tickers (comma-separated)", key="add_box", placeholder="e.g. AMZN, WMT")
        st.date_input("Start", key="start_date", max_value=date.today(), format="YYYY-MM-DD")
        st.date_input("End (inclusive)", key="end_date", max_value=date.today(), format="YYYY-MM-DD")
        st.form_submit_button("Compute", type="primary", on_click=_apply_form, key="compute")

    sb.header("Portfolio")
    choice = sb.radio("Portfolio", PORTFOLIOS, key="portfolio", horizontal=False)
    settings = {"portfolio": choice}
    if choice == "Mean-variance":
        settings["mode"] = sb.radio("Choose by", MV_MODES, key="mv_mode")
        if settings["mode"] == MV_MODES[0]:
            settings["lam"] = sb.select_slider("Risk aversion lambda (log scale)", options=LAMBDA_STEPS, value=5,
                                               key="lam")
        elif settings["mode"] == MV_MODES[1]:
            settings["target_return"] = sb.number_input("Target return (% a year)", value=25.0, step=1.0,
                                                        key="target_return") / 100
        else:
            settings["target_vol"] = sb.number_input("Target risk (volatility, % a year)", value=20.0, step=1.0,
                                                     min_value=0.1, key="target_vol") / 100
        settings["rf"] = sb.number_input("Risk-free rate (% a year, for the Sharpe ratio)", value=0.0, step=0.25,
                                         key="rf") / 100
    elif choice == "Minimum-norm":
        settings["model"] = sb.radio("Factor model", ["FF5", "FF3"], key="ff_model", horizontal=True)
        names = factor_names(settings["model"])
        settings["target"] = sb.selectbox("Target factor", names, index=names.index("HML") if "HML" in names else 0,
                                          key="target_factor")
        settings["intercept"] = sb.checkbox("Intercept in the factor regressions", value=True, key="intercept")

    sb.header("Allocation")
    settings["capital"] = sb.number_input("Capital", value=100_000.0, min_value=1.0, step=10_000.0, key="capital")
    sb.caption(money(settings["capital"]))                 # number_input cannot show $ or thousands separators
    settings["whole_shares"] = sb.checkbox("Whole shares only", value=True, key="whole_shares")
    return st.session_state["request"], settings
