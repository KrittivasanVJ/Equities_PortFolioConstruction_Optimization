"""Portfolio construction app (INFO 7374). Run with:  streamlit run app/app.py

The app only collects inputs, calls the `portfolio` library (src/portfolio/) and displays the results; all
portfolio math lives in the library, whose functions match notebooks 02 to 05 (see tests/).
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", Path(__file__).resolve().parent):         # the library as `portfolio`; the app modules
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import portfolio as pf  # noqa: E402
import inputs  # noqa: E402
import messages  # noqa: E402
import views  # noqa: E402

st.set_page_config(page_title="Portfolio construction", layout="wide")


# ---------------------------------------------------------------- cached data loading (returns copies)
@st.cache_data(show_spinner="Loading prices ...")
def load_prices(tickers_sorted, start, end, cache_path):
    """Daily returns for the sorted ticker tuple, with the library's warnings as plain strings."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = pf.load_returns(list(tickers_sorted), start, end, cache_path=cache_path)
    return r, [str(w.message) for w in caught]


@st.cache_data(show_spinner=False)
def load_factors(model):
    return pf.load_ff_factors(model)


def factor_names(model):
    return list(load_factors(model)[0].columns)


def record(fn, *args, **kwargs):
    """Call a library function and return (result, warning messages)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = fn(*args, **kwargs)
    return out, [str(w.message) for w in caught]


# ---------------------------------------------------------------- portfolio computations (library calls only)
def compute(choice, settings, returns):
    """Weights and statistics of the chosen portfolio, all from the library."""
    names = list(returns.columns)
    mu, Sigma = pf.estimate_moments(returns)
    res = {"names": names, "warnings": []}
    if choice in ("GMVP", "Mean-variance"):
        w_g, wg = record(pf.gmvp_weights, Sigma)
        w_eq = pf.equal_weights(len(names))
        rf = settings.get("rf", 0.0)
        res["warnings"] += wg
        if choice == "GMVP":
            w, lam = w_g, None
        else:
            if settings["mode"] == inputs.MV_MODES[0]:
                lam = settings["lam"]
            elif settings["mode"] == inputs.MV_MODES[1]:
                lam = pf.lambda_for_target_return(mu, Sigma, settings["target_return"])
            else:
                lam = pf.lambda_for_target_vol(mu, Sigma, settings["target_vol"])
            w, wm = record(pf.mean_variance_weights, mu, Sigma, lam)
            res["warnings"] += wm
        rows = {choice if choice == "GMVP" else f"Mean-variance (lambda = {lam:.4g})": w, "Equal weight": w_eq}
        if choice == "Mean-variance":
            rows["GMVP"] = w_g
        res["stats"] = {k: {**pf.annualised_stats(v, mu, Sigma, rf=rf), "Gross exposure": pf.exposure(v)["gross"]}
                        for k, v in rows.items()}
        res.update(weights=pd.Series(w, index=names), lam=lam, rf=rf, exposure=pf.exposure(w))
    else:
        F, rf_d, excess = pf.factor_inputs(returns, settings["model"])
        (B, alpha, r2, E), we = record(pf.estimate_loadings, excess, F, settings["intercept"])
        w = pf.minimum_norm_weights(B, settings["target"])
        k = list(B.index).index(settings["target"])
        res.update(weights=pd.Series(w, index=names), exposure=pf.exposure(w), B=B,
                   table=pf.weightage_table(w, names, capital=settings["capital"]),
                   achieved=pf.achieved_exposures(B, w), target=pd.Series(pf.unit_vector(len(B), k), index=B.index),
                   tracking=pf.tracking_stats(pf.portfolio_returns(excess, w), F[settings["target"]]))
        res["warnings"] += we
    return res


# ---------------------------------------------------------------- page
st.title("Portfolio construction")
st.caption("GMVP, mean-variance and minimum-norm (factor-mimicking) portfolios from daily adjusted closes. "
           "All figures are in-sample: estimated and evaluated on the same period.")

cache_path = inputs.app_cache_path(ROOT)
request, settings = inputs.sidebar(factor_names)
choice = settings["portfolio"]

problems = inputs.validate_request(request)
if problems:
    for p in problems:
        st.error(p)
    st.stop()

tickers, start, end = request["tickers"], str(request["start"]), str(request["end"])
try:
    if choice == "Minimum-norm":                                     # coverage first: no download for impossible dates
        pf.check_factor_coverage(start, end, load_factors(settings["model"])[0])
    returns, load_warnings = load_prices(tuple(sorted(tickers)), start, end, str(cache_path))
except ValueError as exc:
    st.error(messages.explain_error(exc))
    st.stop()
except Exception as exc:                                             # network or other unexpected loading failure
    st.error(messages.download_failed(exc))
    st.stop()
returns = returns[[t for t in tickers if t in returns.columns]]      # back to the user's ticker order

views.banner(tickers, list(returns.columns), returns, load_warnings)
first_day, last_day = returns.index[0].date(), returns.index[-1].date()   # the period actually used (for labels)

try:
    res = compute(choice, settings, returns)
    (prices, price_date, last_available) = pf.last_prices(res["names"], end, cache_path=cache_path)
    (positions, cash), alloc_warnings = record(pf.allocate_shares, res["weights"], prices, settings["capital"],
                                               settings["whole_shares"])
except ValueError as exc:
    st.error(messages.explain_error(exc))
    st.stop()
for m in res["warnings"]:
    st.warning(messages.explain_warning(m))

tab_w, tab_r = st.tabs(["Weights", "Risk and return"])
with tab_w:
    label = {"GMVP": "GMVP", "Mean-variance": "Mean-variance", "Minimum-norm": f"Minimum-norm ({settings.get('target')})"}
    left, right = st.columns([1, 1])
    with left:
        st.subheader(f"{label[choice]} weights")
        views.weights_table(res["weights"])
        if choice == "Minimum-norm":
            st.markdown(f"**Net exposure:** {res['exposure']['net']:+.2%} &nbsp; **Gross exposure:** "
                        f"{res['exposure']['gross']:.2%} (no budget constraint: the rest of the capital is in "
                        f"T-bills)")
        else:
            st.markdown(f"**Weights total:** {res['exposure']['net']:.2%} &nbsp; **Gross exposure:** "
                        f"{res['exposure']['gross']:.2%}")
    with right:
        views.weights_chart(res["weights"], f"{label[choice]} weights")
        st.caption(f"Estimated from the daily returns of {first_day} to {last_day} (in-sample).")
    if choice == "Minimum-norm":
        st.subheader("Portfolio weightage, including cash")
        views.weightage_view(res["table"])
        st.caption("Positions per $1 of capital on excess returns; the cash line (T-bills at the risk-free rate) "
                   "includes the proceeds of short positions, so the column totals 100%.")
    views.allocation_view(positions, cash, settings["capital"], price_date, last_available, settings["whole_shares"],
                          alloc_warnings)

with tab_r:
    if choice in ("GMVP", "Mean-variance"):
        st.subheader("Risk and return (in-sample, annualised)")
        if res["lam"] is not None:
            st.markdown(f"**Risk aversion lambda used:** {res['lam']:.4g}")
        views.stats_table(res["stats"], f"In-sample: estimated and evaluated on {first_day} to {last_day}; Sharpe ratio with "
                                        f"a risk-free rate of {res['rf']:.2%} a year.")
    else:
        st.subheader(f"Factor exposures (in-sample, {settings['model']})")
        views.exposures_table(res["achieved"], res["target"])
        t = res["tracking"]
        c1, c2 = st.columns(2)
        c1.metric(f"Tracking error vs {settings['target']} (in-sample, annualised)", f"{t['tracking error']:.2%}")
        c2.metric(f"Correlation with {settings['target']} (in-sample)", f"{t['correlation']:.3f}")
