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
MN_TARGET = "HML"            # the minimum-norm target factor (fixed in this demo; the library accepts any of the five)
LAMBDA_STEPS = [0.5, 0.75, 1, 1.5, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750,
                1000, 2000, 5000, 10000]                       # log-like 1-2-5 grid, default 5
LAMBDA_HELP = ("Steps are spaced logarithmically, because the portfolio changes much more between 0.5 and 5 "
               "than between 5,000 and 10,000.")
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


def sidebar():
    """Draw the sidebar; returns the data request and the current settings.

    Demo simplifications: the mean-variance portfolio is chosen by its risk aversion lambda only (the app uses
    rf = 0: Sharpe ratio = return / volatility, tangency at rf = 0), and the minimum-norm portfolio mimics
    MN_TARGET (shown read-only); the factor model is always FF5 with an intercept.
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
        settings["lam"] = sb.select_slider("Risk aversion λ (0.5 to 10,000)", options=LAMBDA_STEPS, value=5,
                                           key="lam", help=LAMBDA_HELP)
    elif choice == "Minimum-norm":
        settings["target"] = MN_TARGET
        sb.markdown(f"Target factor: **{MN_TARGET}** (value)")

    sb.header("Allocation")
    settings["capital"] = sb.number_input("Capital", value=100_000.0, min_value=1.0, step=10_000.0, key="capital")
    sb.caption(money(settings["capital"]))                 # number_input cannot show $ or thousands separators
    settings["whole_shares"] = sb.checkbox("Whole shares only", value=True, key="whole_shares")
    return st.session_state["request"], settings
