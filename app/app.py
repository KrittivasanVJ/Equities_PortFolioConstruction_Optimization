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


def record(fn, *args, **kwargs):
    """Call a library function and return (result, warning messages)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = fn(*args, **kwargs)
    return out, [str(w.message) for w in caught]


# ---------------------------------------------------------------- cached data loading (st.cache_data returns copies)
@st.cache_data(show_spinner="Loading prices ...")
def load_prices(tickers_sorted, start, end, cache_path):
    """Daily returns for the sorted ticker tuple, with the library's warnings as plain strings."""
    return record(pf.load_returns, list(tickers_sorted), start, end, cache_path=cache_path)


@st.cache_data(show_spinner=False)
def load_log(tickers_sorted, start, end, cache_path):
    """Daily log returns for the minimum-norm portfolio (notebook 04), with the library's warnings."""
    return record(pf.load_log_returns, list(tickers_sorted), start, end, cache_path=cache_path)


@st.cache_data(show_spinner=False)
def load_factor_file():
    """The Fama-French five-factor file: the five factors and RF, in decimals."""
    return pf.load_ff5()


@st.cache_data(show_spinner=False)
def cached_last_prices(names, end, cache_path, cache_mtime):
    """The library's last_prices; keyed on the cache file's modification time so a refreshed cache is re-read."""
    return pf.last_prices(list(names), end, cache_path=cache_path)


@st.cache_data(show_spinner=False)
def cached_coverage(names, start, end, cache_path, cache_mtime):
    return pf.price_coverage(list(names), start, end, cache_path=cache_path)


# ---------------------------------------------------------------- portfolio computations (library calls only, cached)
SETTING_KEYS = {"GMVP": [], "Mean-variance": ["lam", "rf"], "Minimum-norm": ["target", "capital"]}


@st.cache_data(show_spinner=False)
def compute(choice, settings, data_key, _returns, _log_returns=None):
    """Weights and statistics of the chosen portfolio, all from the library.

    data_key identifies the returns (tickers, dates, cache file and its modification time); the DataFrames
    themselves (`_returns`, and `_log_returns` for minimum-norm; not hashed by st.cache_data) are the ones the
    cached loaders returned for that key.
    """
    returns = _returns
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
            lam = settings["lam"]
            w, wm = record(pf.mean_variance_weights, mu, Sigma, lam)
            res["warnings"] += wm
        chosen = choice if choice == "GMVP" else f"Mean-variance (lambda = {lam:.4g})"
        rows = {chosen: w, "Equal weight": w_eq}
        if choice == "Mean-variance":
            rows["GMVP"] = w_g
        res["stats"] = {k: {**pf.annualised_stats(v, mu, Sigma, rf=rf), "Gross exposure": pf.exposure(v)["gross"]}
                        for k, v in rows.items()}
        res.update(weights=pd.Series(w, index=names), lam=lam, rf=rf, exposure=pf.exposure(w), chosen=chosen)
    else:
        F, rf_d, L = pf.factor_inputs(_log_returns)                  # notebook 04: log returns, five factors, RF
        (B, alpha, r2, E), we = record(pf.estimate_loadings, L, F)
        w = pf.minimum_norm_weights(B, settings["target"])
        k = list(B.index).index(settings["target"])
        decomp = pf.intercept_decomposition(L, w, alpha, rf=rf_d)
        target_returns = F[settings["target"]]
        res.update(weights=pd.Series(w, index=names), exposure=pf.exposure(w), B=B,
                   table=pf.weightage_table(w, names, capital=settings["capital"]),
                   achieved=pf.achieved_exposures(B, w), target=pd.Series(pf.unit_vector(len(B), k), index=B.index),
                   tracking=pf.tracking_stats(decomp["portfolio"], target_returns), decomp=decomp,
                   growth={"mimicking portfolio (stock positions)": pf.log_growth(decomp["portfolio"]),
                           f"{settings['target']} factor": pf.growth_path(target_returns),
                           "portfolio minus its weighted intercept": pf.log_growth(
                               decomp["portfolio minus intercept"])},
                   growth_dates=L.index)
        res["warnings"] += we
    return res


@st.cache_data(show_spinner=False)
def gmvp_chart_data(data_key, _returns):
    """02 A11 and A12: risk contributions of equal weight and the GMVP, and the volatility comparison."""
    returns = _returns
    _, Sigma = pf.estimate_moments(returns)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                            # already reported by compute()
        w_g = pf.gmvp_weights(Sigma)
    w_eq = pf.equal_weights(len(w_g))
    return {"weights": {"Equal weight": w_eq, "GMVP": w_g},
            "contributions": {"Equal weight": pf.risk_contributions(w_eq, Sigma),
                              "GMVP": pf.risk_contributions(w_g, Sigma)},
            "volatility": pf.volatility_comparison(returns, w_g)}


@st.cache_data(show_spinner=False)
def frontier_data(data_key, _returns, rf):
    """03 A6/A7: the frontier, the tangency portfolio (None if it does not exist) and the stocks' statistics."""
    returns = _returns
    mu, Sigma = pf.estimate_moments(returns)
    out = {"frontier": pf.efficient_frontier(mu, Sigma), "stocks": pf.asset_stats(returns), "tangency": None,
           "no_tangency": None}
    try:
        w_t, lam_t = pf.tangency_weights(mu, Sigma, rf=rf)
        out["tangency"] = {"lam": lam_t, **pf.annualised_stats(w_t, mu, Sigma, rf=rf)}
    except ValueError as exc:
        out["no_tangency"] = str(exc)
    return out


LAMBDA_PATH = (inputs.LAMBDA_STEPS[0], inputs.LAMBDA_STEPS[-1], 81)     # the slider's range


@st.cache_data(show_spinner=False)
def weights_path_data(data_key, _returns):
    """03 A5: mean-variance weights over a log grid spanning the lambda slider."""
    returns = _returns
    mu, Sigma = pf.estimate_moments(returns)
    lambdas = pf.lambda_grid(*LAMBDA_PATH)
    return lambdas, pf.weights_path(mu, Sigma, lambdas)


@st.cache_data(show_spinner=False, max_entries=256)
def spec(builder, key, _args):
    """A finished Vega-Lite spec from views.<builder>(*_args), cached under `key` (the data key plus the settings
    the chart depends on): building and validating Altair charts is the slowest part of a rerun, so an unchanged
    chart is never rebuilt. The arguments themselves are not hashed."""
    return getattr(views, builder)(*_args)


@st.cache_data(show_spinner=False)
def data_tab_data(data_key, _returns):
    return pf.asset_stats(_returns), pf.correlation_matrix(_returns)


# ---------------------------------------------------------------- tabs
def charts_tab(choice, settings, res, returns, data_key):
    names = res["names"]
    if choice == "GMVP":
        cd = gmvp_chart_data(data_key, returns)
        rc_specs = spec("risk_contribution_specs", data_key,
                        (views.risk_contribution_frame(names, cd["weights"], cd["contributions"]),))
        for col, s_ in zip(st.columns(len(rc_specs)), rc_specs):
            with col:
                views.show_spec(s_, 340)
        st.caption("Risk contribution of stock i = w_i (Sigma w)_i / (w' Sigma w): its share of the portfolio's "
                   "variance. For the GMVP every stock's risk contribution equals its weight.")
        views.show_spec(spec("volatility_comparison_spec", data_key, (cd["volatility"],)), 200)
    elif choice == "Mean-variance":
        fd = frontier_data(data_key, returns, res["rf"])
        s = res["stats"]
        points = {"GMVP": ("GMVP", s["GMVP"]["Volatility"], s["GMVP"]["Expected return"]),
                  "Equal weight": ("equal weight", s["Equal weight"]["Volatility"], s["Equal weight"]["Expected return"])}
        if fd["tangency"]:
            t = fd["tangency"]
            points[f"Tangency (lambda = {t['lam']:.3g})"] = ("tangency (max Sharpe)", t["Volatility"],
                                                              t["Expected return"])
        fr = fd["frontier"]
        colors = views.ticker_colors(names)
        frontier = spec("frontier_spec", (data_key, res["rf"]),
                        (views.frontier_frame(fr), views.frontier_points_frame(points, fd["stocks"], fr["x_max"],
                                                                               fr["y_range"]),
                         fr["x_max"], fr["y_range"], colors))
        views.show_spec(views.mark_chosen(frontier, res["chosen"], s[res["chosen"]]["Volatility"],
                                          s[res["chosen"]]["Expected return"]), 520)
        notes = [f"Volatility up to 1.3 x the most volatile stock ({fr['x_max']:.0%}). "
                 f"Crosses: single stocks, in the same colours as in the other charts."]
        if s[res["chosen"]]["Volatility"] > fr["x_max"]:
            notes.append(f"The chosen portfolio (volatility {s[res['chosen']]['Volatility']:.1%}) lies beyond the "
                         f"frame.")
        if fd["no_tangency"]:
            notes.append(f"No tangency portfolio at a risk-free rate of {res['rf']:.2%}: it is not below the GMVP's "
                         f"expected return.")
        else:
            notes.append(f"Tangency portfolio at a risk-free rate of {res['rf']:.2%}: Sharpe ratio "
                         f"{fd['tangency']['Sharpe ratio']:.2f}.")
        st.caption(" ".join(notes))
        lambdas, W = weights_path_data(data_key, returns)
        lam_range = (float(lambdas[0]), float(lambdas[-1]))
        path = spec("weights_path_spec", data_key, (views.weights_path_frame(lambdas, W, names), lam_range,
                                                     colors))
        views.show_spec(views.mark_lambda(path, res["lam"], lam_range), 360)
        if not lam_range[0] <= res["lam"] <= lam_range[1]:
            st.caption(f"The chosen lambda ({res['lam']:.4g}) lies outside the plotted range {lam_range[0]:g} to "
                       f"{lam_range[1]:,.0f}.")
        if len(names) > len(views.TICKER_PALETTE):
            st.caption(f"More than {len(views.TICKER_PALETTE)} tickers: the colours repeat.")
    else:
        target = settings["target"]
        mkey = (data_key, target)
        views.show_spec(spec("heatmap_spec", mkey,
                             (views.matrix_frame(res["B"], "factor", "stock", "loading"), "stock", "factor", "loading",
                              "Factor loadings B (FF5, in-sample; rows = factors, columns = stocks)",
                              "+.2f", names, list(res["B"].index), None, 0.8)), views.heatmap_height(len(res["B"])))
        views.show_spec(spec("exposures_spec", mkey, (res["achieved"], res["target"])), 300)
        views.show_spec(spec("growth_spec", mkey, (views.growth_frame({k: (res["growth_dates"], g)
                                                                        for k, g in res["growth"].items()}),
                                                   target)), 360)
        d = res["decomp"]
        contrib = d["contributions (annualised)"].to_frame("w_i x alpha_i (annualised)")
        contrib.loc["Total: portfolio intercept w'alpha"] = d["intercept (annualised)"]
        contrib = contrib.rename_axis("stock").reset_index()          # a real column, so the total's label fits
        st.markdown("**Contributions to the portfolio's intercept** (in-sample, annualised, largest first)")
        st.dataframe(contrib.style.format({"w_i x alpha_i (annualised)": "{:+.2%}"}), width="stretch",
                     hide_index=True)
        st.caption("The dashed line removes the portfolio's weighted intercept w'alpha from each day's return; what "
                   "remains moves with the target factor plus the residual noise.")


# ---------------------------------------------------------------- backtest (library calls only, cached)
METHOD = {"GMVP": "gmvp", "Mean-variance": "mv", "Minimum-norm": "mn"}


@st.cache_data(show_spinner="Running the backtest ...")
def backtest_data(data_key, _returns, choice, settings_items, lam, train_days, hold_days, cost_bps, _w,
                  _log_returns=None):
    """Rolling out-of-sample backtest of the chosen portfolio and its benchmark (notebook 05), plus the in-sample
    row of the same portfolio. Keyed on the data, the portfolio settings and the backtest settings."""
    settings = dict(settings_items)
    method = METHOD[choice]
    rf = settings.get("rf", 0.0)
    if method == "mn":
        bt, warn = record(pf.min_norm_backtest, _log_returns, train_days, hold_days, settings["target"], cost_bps)
        L_, F_, rf_ = bt["inputs"]
        in_sample = pf.in_sample_summary(L_, _w, cash_rf=rf_)            # with its cash remainder, like the backtest
        detail = pf.tracking_attribution(bt)
    else:
        bt, warn = record(pf.stock_backtest, _returns, method, train_days, hold_days, lam if lam else 1.0, cost_bps)
        in_sample = pf.in_sample_summary(_returns, _w, rf=rf)
        detail = pf.predicted_vs_realised(bt, method)
    keys = (method, pf.BENCHMARK[method])
    return {"summary": pf.backtest_summary(bt, method, rf), "in_sample": in_sample, "detail": detail,
            "growth": {k: pf.growth_drawdown(bt["net"][k]) for k in keys}, "dates": bt["net"].index,
            "n_rebalances": len(bt["records"]), "rf": rf, "warnings": sorted(set(warn)), "method": method}


def backtest_tab(choice, settings, res, returns, data_key, chosen_settings, first_day, last_day, log_ret=None):
    st.subheader("Rolling backtest (out-of-sample)")
    st.markdown("At each rebalance the weights are estimated from the previous **training** days only, then held "
                "unchanged for the next **holding** days; the portfolio's realised returns over those days are what "
                "an investor following the rule would have earned. Nothing runs until you press **Run backtest**.")
    with st.form("bt_form"):
        c1, c2, c3 = st.columns(3)
        train = c1.number_input("Training days", min_value=pf.MIN_TRADING_DAYS, value=252, step=21, key="bt_train")
        hold = c2.number_input("Holding days", min_value=1, value=21, step=1, key="bt_hold")
        cost = c3.number_input("Costs (bps per unit of turnover)", min_value=0.0, value=0.0, step=5.0, key="bt_cost")
        run = st.form_submit_button("Run backtest", type="primary", key="bt_run")
    settings_items = tuple(sorted(chosen_settings.items()))
    this_run = (data_key, choice, settings_items, int(train), int(hold), float(cost))
    if run:
        st.session_state["bt_ran_for"] = this_run
    ran_for = st.session_state.get("bt_ran_for")
    if ran_for is None:
        st.info("Choose the settings and press Run backtest.")
        return
    if ran_for != this_run:
        st.info("The data, the portfolio settings or the backtest settings changed since the last run; press Run "
                "backtest to run it again.")
        return
    try:
        bd = backtest_data(data_key, returns, choice, settings_items, res.get("lam"), int(train), int(hold),
                           float(cost), res["weights"].to_numpy(), log_ret)
    except ValueError as exc:
        st.error(messages.explain_error(exc))
        return
    for m in bd["warnings"]:
        st.warning("In some training windows: " + messages.explain_warning(m))
    method, bench = bd["method"], pf.BENCHMARK[bd["method"]]
    target = settings.get("target")
    names = {"gmvp": "GMVP", "mv": f"Mean-variance (lambda = {res.get('lam') or 0:.4g})",
             "mn": f"Minimum-norm ({target})", "ew": "Equal weight", "factor": f"{target} factor"}
    dates = bd["dates"]
    rows = {f"{names[method]} (out-of-sample)": bd["summary"][method],
            f"{names[bench]} (out-of-sample)": bd["summary"][bench],
            f"{names[method]} (in-sample)": bd["in_sample"]}
    sharpe = f"Sharpe (rf = {bd['rf']:.2%})"
    views.backtest_table(rows, sharpe)
    st.caption(f"Out-of-sample: {dates[0].date()} to {dates[-1].date()} ({len(dates):,} days, {bd['n_rebalances']} "
               f"rebalances), training {int(train)} days, holding {int(hold)} days, costs {float(cost):g} bps per unit "
               f"of turnover. The in-sample row is the whole-sample portfolio of the other tabs, held over {first_day} to "
               f"{last_day}." + (" Minimum-norm is the total return of the positions plus the cash remainder at RF; "
                                 "its factor benchmark is an excess return." if method == "mn" else ""))
    series = [names[method], names[bench]]
    growth_df, dd_df, ruins = views.backtest_frames({names[k]: bd["growth"][k] for k in (method, bench)}, dates)
    views.show_spec(spec("backtest_growth_spec", ("bt growth", ran_for), (growth_df, ruins, series)), 320)
    views.show_spec(spec("backtest_drawdown_spec", ("bt drawdown", ran_for), (dd_df, series)), 240)
    if len(ruins):
        st.warning("Ruined (value of 1 reached zero): " + ", ".join(f"{r['series']} on {r['date'].date()}"
                                                                 for _, r in ruins.iterrows()) + ".")
    d = bd["detail"]
    if method == "gmvp":
        c1, c2 = st.columns(2)
        with c1:
            views.show_spec(spec("predicted_realised_spec", ("bt pr", ran_for),
                                 (d, "volatility", "GMVP: predicted vs realised volatility per holding period")), 360)
        with c2:
            views.show_spec(spec("predicted_realised_time_spec", ("bt prt", ran_for),
                                 (d, "volatility", "GMVP volatility per holding period")), 360)
    elif method == "mv":
        c1, c2 = st.columns(2)
        with c1:
            views.show_spec(spec("predicted_realised_spec", ("bt prr", ran_for),
                                 (d, "return", "Mean-variance: predicted vs realised return")), 360)
        with c2:
            views.show_spec(spec("predicted_realised_spec", ("bt prv", ran_for),
                                 (d, "volatility", "Mean-variance: predicted vs realised volatility")), 360)
    else:
        st.markdown(f"**Tracking {target}:** out-of-sample vs in-sample")
        views.tracking_table(d, target)
        views.show_spec(spec("exposures_spec", ("bt expo", ran_for),
                             (d["realised exposures"], d["target"], "realised (out-of-sample)",
                              "Realised factor exposures vs target e_k (out-of-sample)")), 300)
        st.markdown(f"**Where the return gap came from** (out-of-sample, annualised): the portfolio's total return "
                    f"{d['portfolio return']:+.2%} vs the {target} factor's {d['factor return']:+.2%}, a gap of "
                    f"{d['gap']:+.2%}.")
        views.attribution_tables(d)
        st.caption("Each stock's out-of-sample log return is split, by a regression over the test period, into "
                   "a factor part and a stock-specific part (its intercept plus residual); with the weights held, "
                   "these two parts plus the cash remainder at RF add up exactly to the portfolio's return. The "
                   "split uses the whole test period's loadings (hindsight): it explains the result, it is not "
                   "something the strategy could know.")
    st.markdown("**How to read this.** *Design:* every weight is estimated from past data only (the training "
                "window before each rebalance). *Simplifications:* no transaction costs unless you set them, "
                "shorting is free and margin is ignored. *Hindsight:* the ticker list was chosen knowing how these "
                "companies did, so even out-of-sample results flatter the method.")


def data_tab(choice, settings, request, returns, load_warnings, cache_path, data_key):
    used = list(returns.columns)
    dropped = views.dropped_reasons(request["tickers"], used, load_warnings)
    st.markdown("**Tickers used:** " + ", ".join(used))
    if dropped:
        st.markdown("**Tickers dropped:**")
        for t, why in dropped.items():
            st.markdown(f"- {t}: {why}")
    else:
        st.markdown("**Tickers dropped:** none")
    mtime = Path(cache_path).stat().st_mtime
    coverage, start_by, end_by = cached_coverage(tuple(used), str(request["start"]), str(request["end"]),
                                                 str(cache_path), mtime)
    stats, corr = data_tab_data(data_key, returns)
    st.subheader(f"Prices per ticker, {request['start']} to {request['end']} (before alignment)")
    table = views.coverage_frame(coverage, stats)
    st.dataframe(table.style.format({"first price": lambda d: str(d.date()), "last price": lambda d: str(d.date()),
                                     "price days": "{:,d}", "annualised mean return": "{:+.2%}",
                                     "annualised volatility": "{:.2%}"}), width="stretch")
    notes = []
    if start_by:
        notes.append(f"{views.join_names(start_by)} {'has' if len(start_by) == 1 else 'have'} the latest first price "
                     f"({coverage.loc[start_by[0], 'first price'].date()}), so the common period starts there.")
    if end_by:
        notes.append(f"{views.join_names(end_by)} {'has' if len(end_by) == 1 else 'have'} the earliest last price "
                     f"({coverage.loc[end_by[0], 'last price'].date()}), so the common period ends there.")
    if not notes:
        notes.append("Every ticker has its first and last price on the same days, so no single ticker limits the "
                     "common period.")
    st.markdown(" ".join(notes))
    st.caption(f"Returns use the dates on which every ticker has a price: {len(returns):,} return days from "
               f"{returns.index[0].date()} to {returns.index[-1].date()}. Mean and volatility are annualised from "
               f"those daily returns (in-sample).")
    views.show_spec(spec("heatmap_spec", ("corr", data_key),
                         (views.matrix_frame(corr, "stock", "stock ", "correlation"), "stock ", "stock", "correlation",
                          "Correlation of daily returns (in-sample)", ".2f", used, used, 1.0)),
                    views.heatmap_height(len(used)))
    if choice == "Minimum-norm":
        X_ff = load_factor_file()
        st.subheader("Factor data")
        st.markdown(f"**Model:** FF5 ({', '.join(pf.FACTOR_NAMES)}; RF only for the cash remainder) &nbsp; **File:** "
                    f"`data/{pf.FF5_FILE}` &nbsp; **Coverage:** {X_ff.index[0].date()} to "
                    f"{X_ff.index[-1].date()} ({len(X_ff):,} trading days)")


# ---------------------------------------------------------------- page
st.title("Portfolio construction")
st.caption("GMVP, mean-variance and minimum-norm (factor-mimicking) portfolios from daily adjusted closes. "
           "All figures are in-sample: estimated and evaluated on the same period.")

cache_path = inputs.app_cache_path(ROOT)
request, settings = inputs.sidebar()
choice = settings["portfolio"]

problems = inputs.validate_request(request)
if problems:
    for p in problems:
        st.error(p)
    st.stop()

tickers, start, end = request["tickers"], str(request["start"]), str(request["end"])
try:
    if choice == "Minimum-norm":                                     # coverage first: no download for impossible dates
        pf.check_factor_coverage(start, end, load_factor_file())
    returns, load_warnings = load_prices(tuple(sorted(tickers)), start, end, str(cache_path))
    log_ret = (load_log(tuple(sorted(tickers)), start, end, str(cache_path))[0] if choice == "Minimum-norm"
               else None)
except ValueError as exc:
    st.error(messages.explain_error(exc))
    st.stop()
except Exception as exc:                                             # network or other unexpected loading failure
    st.error(messages.download_failed(exc))
    st.stop()
returns = returns[[t for t in tickers if t in returns.columns]]      # back to the user's ticker order
if log_ret is not None:
    log_ret = log_ret[list(returns.columns)]

views.banner(tickers, list(returns.columns), returns, load_warnings)
first_day, last_day = returns.index[0].date(), returns.index[-1].date()   # the period actually used (for labels)
data_key = (tuple(returns.columns), start, end, str(cache_path), Path(cache_path).stat().st_mtime)
if len(returns) < pf.TRADING_DAYS:
    st.info(f"{len(returns)} return days for {returns.shape[1]} stocks: weights estimated from short periods are "
            f"noisy and can change a lot with the dates.")

try:
    chosen_settings = {k: settings[k] for k in SETTING_KEYS[choice] if k in settings}
    res = compute(choice, chosen_settings, data_key, returns, log_ret)
    prices, price_date, last_available = cached_last_prices(tuple(res["names"]), end, str(cache_path),
                                                            Path(cache_path).stat().st_mtime)
    (positions, cash), alloc_warnings = record(pf.allocate_shares, res["weights"], prices, settings["capital"],
                                               settings["whole_shares"])
except ValueError as exc:
    st.error(messages.explain_error(exc))
    st.stop()
for m in res["warnings"]:
    st.warning(messages.explain_warning(m))

# Selecting a tab reruns the script, so the heavy tabs (Charts, Data, Backtest) are drawn only while they are
# open; Weights and Risk and return are cheap and always drawn.
tab_w, tab_r, tab_c, tab_d, tab_b = st.tabs(["Weights", "Risk and return", "Charts", "Data", "Backtest"],
                                            key="main_tab", on_change="rerun")
label = {"GMVP": "GMVP", "Mean-variance": "Mean-variance", "Minimum-norm": f"Minimum-norm ({settings.get('target')})"}
with tab_w:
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
        views.show_spec(spec("weights_chart_spec", (data_key, choice, tuple(sorted(chosen_settings.items()))),
                             (res["weights"], f"{label[choice]} weights")),
                        max(220, 34 * len(res["weights"])))           # one readable row per ticker
        st.caption(f"Estimated from the daily returns of {first_day} to {last_day} (in-sample).")
    if choice == "Minimum-norm":
        st.subheader("Portfolio weightage, including cash")
        views.weightage_view(res["table"], settings["capital"])
        st.caption("Positions per $1 of capital; the cash line (the remainder of capital, in T-bills at the risk-free rate) "
                   "includes the proceeds of short positions, so the column totals 100%.")
    views.allocation_view(positions, cash, settings["capital"], price_date, last_available, settings["whole_shares"],
                          alloc_warnings)
    cash_weight = res["table"].loc[views.CASH_LABEL, "weight (% of capital)"] if choice == "Minimum-norm" else None
    st.download_button("Download weights and shares (CSV)", views.results_csv(positions, cash, cash_weight),
                       file_name=views.results_filename(choice, settings.get("target"), first_day, last_day),
                       mime="text/csv", key="download")

with tab_r:
    if choice in ("GMVP", "Mean-variance"):
        st.subheader("Risk and return (in-sample, annualised)")
        if res["lam"] is not None:
            st.markdown(f"**Risk aversion lambda used:** {res['lam']:.4g}")
        views.stats_table(res["stats"], f"In-sample: estimated and evaluated on {first_day} to {last_day}; Sharpe "
                                        f"ratio with a risk-free rate of {res['rf']:.2%} a year.")
    else:
        st.subheader("Factor exposures (in-sample, FF5)")
        views.exposures_table(res["achieved"], res["target"])
        t = res["tracking"]
        c1, c2 = st.columns(2)
        c1.metric(f"Tracking error vs {settings['target']} (in-sample, annualised)", f"{t['tracking error']:.2%}")
        c2.metric(f"Correlation with {settings['target']} (in-sample)", f"{t['correlation']:.3f}")

with tab_c:
    if tab_c.open:
        charts_tab(choice, settings, res, returns, data_key)

with tab_d:
    if tab_d.open:
        data_tab(choice, settings, request, returns, load_warnings, cache_path, data_key)

with tab_b:
    if tab_b.open:
        backtest_tab(choice, settings, res, returns, data_key, chosen_settings, first_day, last_day, log_ret)
