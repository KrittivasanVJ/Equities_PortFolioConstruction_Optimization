"""Tables and charts for each tab. Display only: every number shown is computed by the `portfolio` library.

The functions ending in `_frame`, `results_csv`, `money` and `allocation_styles` are pure (no Streamlit calls):
they only reshape or format library results, so the tests can check them directly.
"""
from __future__ import annotations

import math

import altair as alt
import pandas as pd
import streamlit as st

from messages import explain_warning

RED = "color: #d62728; font-weight: 600"
BLUE, ORANGE, GREEN, GREY, GOLD, RED_HEX = "#1f77b4", "#ff7f0e", "#2ca02c", "#7f7f7f", "#e6b800", "#d62728"
SHORT_COLUMNS = ["target weight", "shares", "value", "actual weight"]     # coloured red on short rows (not price)
CASH_LABEL = "Cash (T-bills at RF)"


# ======================================================================== formatting (pure)
def money(x, signed=False, cents=None):
    """Dollar amount with thousands separators, e.g. $100,000 or -$44,097.31.

    Args:
        signed: show a + sign on positive amounts.
        cents: True/False to show/hide cents; None shows cents only when the amount is not a whole number.
    """
    x = float(x)
    if cents is None:
        cents = round(x, 2) != round(x)
    body = f"{abs(x):,.2f}" if cents else f"{abs(x):,.0f}"
    is_zero = body.strip("0.,") == ""
    sign = "-" if x < 0 and not is_zero else ("+" if signed and not is_zero else "")
    return f"{sign}${body}"


def join_names(names):
    """'AAPL', 'AAPL and MSFT', 'AAPL, MSFT and KO'."""
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def dropped_reasons(requested, used, warn_msgs):
    """{dropped ticker: plain-language reason} from the loading warnings."""
    return {t: next((explain_warning(m) for m in warn_msgs if f"'{t}'" in m), "no usable price data")
            for t in requested if t not in used}


def _red_shorts(df, col):
    """Styler function: colour the rows whose value in `col` is negative (a short position)."""
    return lambda row: [RED if row[col] < 0 else ""] * len(row)


def allocation_styles(row):
    """Styler function for the allocation table: on a short row, colour only SHORT_COLUMNS (never the price)."""
    short = row["target weight"] < 0
    return [RED if short and col in SHORT_COLUMNS else "" for col in row.index]


def allocation_table(positions):
    """The library's allocation, sorted by value, with its realised weight column named "actual weight"."""
    return positions.sort_values("value", ascending=False).rename(columns={"weight": "actual weight"})


def results_csv(positions, cash, cash_weight=None):
    """CSV text with the weights and the share allocation, one row per ticker plus a cash row.

    Args:
        positions: the library's allocate_shares positions.
        cash: the leftover cash from allocate_shares (the cash row's value).
        cash_weight: the cash line's weight from the library's weightage_table (minimum-norm only); left blank
            otherwise (the GMVP and mean-variance weights are fully invested).
    """
    rows = allocation_table(positions)[["target weight", "price", "shares", "value", "actual weight"]]
    cash_row = pd.DataFrame({"target weight": [cash_weight], "price": [None], "shares": [None], "value": [cash],
                             "actual weight": [None]}, index=[CASH_LABEL])
    out = pd.concat([rows.astype(float), cash_row.astype(float)]).rename_axis("holding")
    return out.to_csv(float_format="%.17g")


def results_filename(choice, target, first_day, last_day):
    stem = {"GMVP": "gmvp", "Mean-variance": "mean-variance", "Minimum-norm": f"minimum-norm-{target}"}[choice]
    return f"{stem}_{first_day}_{last_day}.csv"


# ======================================================================== phase 2 views (with the phase 3 polish)
def banner(requested, used, returns, warn_msgs):
    """Tickers used, dropped tickers with the reason, and the date range actually used."""
    dropped = dropped_reasons(requested, used, warn_msgs)
    c1, c2, c3 = st.columns([3, 2, 2])
    c1.markdown("**Tickers used:** " + ", ".join(used))
    c2.markdown(f"**Period used:** {returns.index[0].date()} to {returns.index[-1].date()}")
    c3.markdown(f"**Trading days of returns:** {len(returns)}")
    for t, why in dropped.items():
        st.warning(f"Dropped {t}: {why}")
    for m in warn_msgs:
        if not any(f"'{t}'" in m for t in dropped):
            st.warning(explain_warning(m))


def weights_table(weights):
    """Weights sorted from largest to smallest, shorts in red; the values stay numeric (fractions)."""
    t = weights.sort_values(ascending=False).to_frame("weight")
    t["position"] = ["short" if v < 0 else "long" for v in t["weight"]]
    st.dataframe(t.style.apply(_red_shorts(t, "weight"), axis=1).format({"weight": "{:+.2%}"}),
                 width="stretch")
    return t


def weightage_view(table, capital):
    """The library's stocks-plus-cash table for the minimum-norm portfolio (shorts in red)."""
    dollars = f"dollars (of {money(capital)})"
    table = table.rename(columns={table.columns[1]: dollars})
    table = table.rename_axis("holding").reset_index()        # a real column, so "Cash (T-bills at RF)" is not clipped
    st.dataframe(table.style.apply(lambda row: [RED if row["position"] == "short" else ""] * len(row), axis=1)
                 .format({"weight (% of capital)": "{:+.2%}", dollars: lambda x: money(x, signed=True, cents=False)}),
                 width="stretch", hide_index=True)


def allocation_view(positions, cash, capital, price_date, last_available, whole_shares, warn_msgs):
    """Share counts at the adjusted close on `price_date`, with leftover cash and any rounding warning."""
    st.subheader(f"Shares at the adjusted close on {price_date.date()}")
    if price_date < last_available:
        st.info("The end date is before the last available trading day. Adjusted prices fold in later dividends "
                "and splits, so these share counts are approximate.")
    for m in warn_msgs:
        st.warning(explain_warning(m))
    show = allocation_table(positions)
    fmt = {"target weight": "{:+.2%}", "price": lambda x: money(x, cents=True),
           "shares": "{:,.0f}" if whole_shares else "{:,.4f}", "value": lambda x: money(x, signed=True, cents=True),
           "actual weight": "{:+.2%}"}
    st.dataframe(show.style.apply(allocation_styles, axis=1).format(fmt), width="stretch")
    st.markdown(f"**Leftover cash:** {money(cash, cents=True)} of {money(capital)} "
                "(includes the proceeds of any short positions; margin and borrowing costs are ignored)")


def stats_table(rows, caption):
    """Annualised in-sample statistics, one row per portfolio."""
    df = pd.DataFrame(rows).T
    fmt = {c: ("{:.2f}" if c in ("Sharpe ratio", "Gross exposure") else "{:.2%}") for c in df.columns}
    st.dataframe(df.style.format(fmt), width="stretch")
    st.caption(caption)
    return df


def exposures_table(achieved, target):
    """Achieved factor exposures B w next to the target e_k."""
    df = pd.DataFrame({"target e_k": target, "achieved B w (in-sample)": achieved})
    # display only: values below the shown precision (floating-point noise ~1e-17) are printed as 0, not "-0.0000"
    st.dataframe(df.style.format(lambda x: f"{(0.0 if abs(x) < 5e-5 else x):+.4f}"), width="stretch")
    return df


# ======================================================================== chart data (pure reshaping)
def risk_contribution_frame(names, weights, contributions):
    """Long table for 02 A11's chart: one row per (portfolio, ticker, measure)."""
    rows = []
    for pname in weights:
        for i, t in enumerate(names):
            rows.append({"portfolio": pname, "ticker": t, "measure": "weight (share of money)",
                         "value": float(weights[pname][i])})
            rows.append({"portfolio": pname, "ticker": t, "measure": "risk contribution (share of variance)",
                         "value": float(contributions[pname][i])})
    return pd.DataFrame(rows)


def frontier_frame(frontier):
    """Both frontier branches in one long table (volatility, expected return, kind)."""
    up = frontier["upper"].assign(kind="efficient frontier (upper branch)")
    dn = frontier["lower"].assign(kind="lower branch (inefficient)")
    return pd.concat([up, dn], ignore_index=True)


def frontier_points_frame(points, stocks, x_max=None, y_range=None):
    """Marked portfolios ({label: (kind, volatility, return)}) plus one row per stock.

    With the frame (x_max, y_range), each stock also gets a "placement" for its label (see label_placement)."""
    rows = [{"label": lbl, "kind": kind, "volatility": vol, "expected return": ret}
            for lbl, (kind, vol, ret) in points.items()]
    rows += [{"label": t, "kind": "single stocks", "volatility": float(r["annualised volatility"]),
              "expected return": float(r["annualised mean return"])} for t, r in stocks.iterrows()]
    df = pd.DataFrame(rows)
    if x_max is not None:
        df["placement"] = label_placement(df, x_max, y_range)
    return df


LABEL_SIDES = {"right": ("left", "middle", 8, 0), "left": ("right", "middle", -8, 0),
               "above": ("center", "bottom", 0, -8), "below": ("center", "top", 0, 8)}


def label_placement(df, x_max, y_range, width=760, height=430, char_px=6.5, text_px=13, marker_px=7):
    """Layout only: a side for each stock's label so that labels avoid each other and the markers.

    As in notebook 03 (A6), each stock in order of volatility takes the first side (right, left, above, below)
    whose label box, in approximate screen pixels of the plot area, touches neither an earlier label nor another
    marker; if none is free it takes "right". Returns a list aligned with df's rows (None for non-stock rows).
    """
    y_lo, y_hi = y_range
    to_px = lambda vol, ret: (vol / x_max * width, (ret - y_lo) / (y_hi - y_lo) * height)
    pts = [to_px(v_, r_) for v_, r_ in zip(df["volatility"], df["expected return"])]
    markers = [(x_ - marker_px, y_ - marker_px, x_ + marker_px, y_ + marker_px) for x_, y_ in pts]
    hits = lambda a, b: not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])
    placed, out = [], [None] * len(df)
    stock_rows = [i for i in range(len(df)) if df["kind"].iloc[i] == "single stocks"]
    for i in sorted(stock_rows, key=lambda i: df["volatility"].iloc[i]):
        x_, y_ = pts[i]
        w = char_px * len(str(df["label"].iloc[i]))
        boxes = {"right": (x_ + 8, y_ - text_px / 2, x_ + 8 + w, y_ + text_px / 2),
                 "left": (x_ - 8 - w, y_ - text_px / 2, x_ - 8, y_ + text_px / 2),
                 "above": (x_ - w / 2, y_ + 8, x_ + w / 2, y_ + 8 + text_px),
                 "below": (x_ - w / 2, y_ - 8 - text_px, x_ + w / 2, y_ - 8)}
        others = [m for j, m in enumerate(markers) if j != i] + placed
        side = next((s for s, box in boxes.items() if not any(hits(box, o) for o in others)), "right")
        out[i] = side
        placed.append(boxes[side])
    return out


def weights_path_frame(lambdas, W, names):
    df = pd.DataFrame(W, columns=names).assign(**{"lambda": list(lambdas)})
    return df.melt(id_vars="lambda", var_name="ticker", value_name="weight")


def matrix_frame(M, row_name, col_name, value_name):
    """A DataFrame (rows x columns) as a long table for a heatmap."""
    return M.rename_axis(index=row_name, columns=col_name).stack().rename(value_name).reset_index()


def growth_frame(paths):
    """{series name: (dates, growth of 1)} as a long table."""
    return pd.concat([pd.DataFrame({"date": d, "value of 1": g, "series": name}) for name, (d, g) in paths.items()],
                     ignore_index=True)


def coverage_frame(coverage, stats):
    """Per-ticker coverage before alignment next to the annualised statistics of the aligned returns."""
    return coverage.join(stats)


# ======================================================================== charts
# Each *_spec function builds an Altair chart and returns its validated Vega-Lite spec (a plain dict, data inline),
# so the app can cache the finished spec with st.cache_data; show_spec draws it.
def _spec(chart):
    with alt.data_transformers.disable_max_rows():                  # long periods have more than 5,000 points
        return chart.to_dict()


def show_spec(spec, height):
    st.vega_lite_chart(spec, width="stretch", height=height)


def heatmap_height(n_rows):
    return max(220, 42 * n_rows + 80)


def with_dataset(spec, name, rows):
    """A copy of a cached spec whose named dataset `name` holds `rows` (the marks that change with the settings)."""
    return {**spec, "datasets": {**spec.get("datasets", {}), name: rows}}


def without_layers_using(spec, name):
    """A copy of a cached spec without the layers that read the named dataset `name`."""
    keep = [layer for layer in spec["layer"] if layer.get("data", {}).get("name") != name]
    return {**spec, "layer": keep}


def mark_chosen(spec, label, volatility, expected_return):
    """The frontier spec with the chosen portfolio's point."""
    return with_dataset(spec, "chosen", [{"label": label, "kind": "chosen portfolio", "volatility": volatility,
                                          "expected return": expected_return}])


def mark_lambda(spec, lam, lam_range):
    """The weights-path spec with the chosen lambda marked, or without the marker if lambda is outside the range."""
    if lam_range[0] <= lam <= lam_range[1]:
        return with_dataset(spec, "chosen_lambda", [{"lambda": lam, "label": f"chosen lambda = {lam:.4g}"}])
    return without_layers_using(spec, "chosen_lambda")


def weights_chart_spec(weights, title):
    """Horizontal bar chart of the weights, longest bar first, shorts in red; the x-axis always has a 0% tick."""
    df = weights.rename("weight").rename_axis("ticker").reset_index()
    df["position"] = ["short" if v < 0 else "long" for v in df["weight"]]
    ticks = weight_ticks(df["weight"])
    bars = (alt.Chart(df, title=title).mark_bar()
            .encode(x=alt.X("weight:Q", axis=alt.Axis(format="%", values=ticks), title="weight (fraction of capital)",
                            scale=alt.Scale(domain=[ticks[0], ticks[-1]], nice=False)),
                    y=alt.Y("ticker:N", sort="-x", title="ticker", axis=alt.Axis(labelOverlap=False)),
                    color=alt.Color("position:N", scale=alt.Scale(domain=["long", "short"], range=[BLUE, RED_HEX]),
                                    title="position"),
                    tooltip=["ticker", alt.Tooltip("weight:Q", format="+.2%")]))
    zero = alt.Chart(pd.DataFrame({"weight": [0.0]})).mark_rule(color="black", strokeWidth=0.8).encode(x="weight:Q")
    return _spec(bars + zero)


def weight_ticks(values, max_ticks=8):
    """Layout only: evenly spaced axis ticks that cover the values and always include 0 (e.g. -50%, -25%, 0%, ...)."""
    lo, hi = min(min(values), 0.0), max(max(values), 0.0)
    for step in (0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1.0, 2.0, 2.5, 5.0, 10.0, 20.0, 50.0):
        a, b = math.floor(lo / step), math.ceil(hi / step)
        if b - a <= max_ticks:
            return [round(k * step, 10) for k in range(a, b + 1)]
    return [lo, 0.0, hi]


TICKER_PALETTE = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1", "#ff9da7",
                  "#9c755f", "#bab0ac"]                       # Tableau 10: ten clearly distinct hues


def ticker_colors(tickers):
    """{ticker: colour} in the user's ticker order; every chart that colours by ticker uses this mapping.

    After ten tickers the palette repeats (the app says so)."""
    return {t: TICKER_PALETTE[i % len(TICKER_PALETTE)] for i, t in enumerate(tickers)}


def _ticker_scale(colors):
    return alt.Scale(domain=list(colors), range=list(colors.values()))


RC_MEASURES = ["weight (share of money)", "risk contribution (share of variance)"]


def risk_contribution_specs(df):
    """02 A11: weight vs risk contribution per stock, one chart per portfolio (shown side by side)."""
    specs = []
    for pname, part in df.groupby("portfolio", sort=False):
        specs.append(_spec(
            alt.Chart(part, title=f"{pname}: weight vs risk contribution (in-sample)").mark_bar()
            .encode(x=alt.X("ticker:N", sort=list(part["ticker"].unique()), title="ticker"),
                    xOffset=alt.XOffset("measure:N", sort=RC_MEASURES),
                    y=alt.Y("value:Q", axis=alt.Axis(format="%"), title="share of portfolio"),
                    color=alt.Color("measure:N", scale=alt.Scale(domain=RC_MEASURES, range=[BLUE, RED_HEX]),
                                    title=None, legend=alt.Legend(orient="bottom", labelLimit=320, columns=1)),
                    tooltip=["ticker", "measure", alt.Tooltip("value:Q", format=".1%")])))
    return specs


def volatility_comparison_spec(comparison):
    """02 A12: GMVP volatility against equal weight and the calmest single stock."""
    df = comparison.rename("volatility").rename_axis("portfolio").reset_index()
    base = alt.Chart(df, title="Volatility: GMVP vs benchmarks (in-sample, annualised)").encode(
        y=alt.Y("portfolio:N", sort=list(df["portfolio"]), title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("volatility:Q", axis=alt.Axis(format="%"), title="annualised volatility",
                scale=alt.Scale(domainMin=0)))
    bars = base.mark_bar().encode(color=alt.Color("portfolio:N", sort=list(df["portfolio"]),
                                                  scale=alt.Scale(range=[GREY, ORANGE, BLUE]), legend=None),
                                  tooltip=["portfolio", alt.Tooltip("volatility:Q", format=".2%")])
    text = base.mark_text(align="left", dx=4).encode(text=alt.Text("volatility:Q", format=".1%"))
    return _spec(bars + text)


LINE_KINDS = ["efficient frontier (upper branch)", "lower branch (inefficient)"]
MARK_KINDS = ["GMVP", "tangency (max Sharpe)", "equal weight"]
FRONTIER_KINDS = LINE_KINDS + ["chosen portfolio"] + MARK_KINDS + ["single stocks"]
LINE_LEGEND = alt.Legend(orient="right", labelLimit=260, symbolType="stroke", symbolSize=900, symbolStrokeWidth=2)
MARK_LEGEND = alt.Legend(orient="right", labelLimit=260, symbolSize=140, symbolStrokeWidth=0.6)


def frontier_spec(curve, points, x_max, y_range, colors):
    """03 A6/A7: analytical frontier (upper solid, lower dashed) with the marked portfolios and stocks.

    Each group has its own legend, drawn with its own symbol: the branches as a solid and a dashed line, the
    chosen portfolio as a hollow ring, the GMVP / tangency / equal weight as filled shapes. Stocks are crosses in
    their ticker colours (`colors`, as in every other chart), labelled on the chart. The chosen portfolio is a
    separate layer reading the named dataset "chosen" (filled in by mark_chosen), so the cached spec does not change
    when lambda does.
    """
    x = alt.X("volatility:Q", scale=alt.Scale(domain=[0, x_max]), axis=alt.Axis(format="%"),
              title="annualised volatility")
    y = alt.Y("expected return:Q", scale=alt.Scale(domain=list(y_range)), axis=alt.Axis(format="%"),
              title="annualised expected return")
    tip = ["label:N", "kind:N", alt.Tooltip("volatility:Q", format=".2%"), alt.Tooltip("expected return:Q", format=".2%")]
    lines = (alt.Chart(curve).mark_line(clip=True, strokeWidth=2)
             .encode(x=x, y=y, order="expected return:Q",
                     color=alt.Color("kind:N", scale=alt.Scale(domain=LINE_KINDS, range=[BLUE, BLUE]),
                                     title="frontier", legend=LINE_LEGEND),
                     strokeDash=alt.StrokeDash("kind:N", scale=alt.Scale(domain=LINE_KINDS, range=[[1, 0], [6, 4]]),
                                               title="frontier", legend=LINE_LEGEND)))
    marked = (alt.Chart(points).transform_filter(alt.FieldOneOfPredicate(field="kind", oneOf=MARK_KINDS))
              .mark_point(clip=True, size=160, filled=True, opacity=0.95, stroke="black", strokeWidth=0.6)
              .encode(x=x, y=y, tooltip=tip,
                      color=alt.Color("kind:N", scale=alt.Scale(domain=MARK_KINDS, range=[GREEN, GOLD, ORANGE]),
                                      title="portfolios", legend=MARK_LEGEND),
                      shape=alt.Shape("kind:N", scale=alt.Scale(domain=MARK_KINDS,
                                                                range=["diamond", "square", "triangle-up"]),
                                      title="portfolios", legend=MARK_LEGEND)))
    stock_pts = (alt.Chart(points).transform_filter(alt.datum.kind == "single stocks")
                 .mark_point(clip=True, size=120, filled=True, shape="cross", opacity=0.95)
                 .encode(x=x, y=y, tooltip=tip, color=alt.Color("label:N", scale=_ticker_scale(colors), legend=None)))
    stocks = points[points["kind"] == "single stocks"]
    layers = lines + marked + stock_pts
    for side, (align, baseline, dx, dy) in LABEL_SIDES.items():
        part = stocks[stocks["placement"] == side]
        if len(part):
            layers = layers + (alt.Chart(part).mark_text(align=align, baseline=baseline, dx=dx, dy=dy, clip=True,
                                                          fontSize=11, fontWeight="bold")
                               .encode(x=x, y=y, text="label:N",
                                       color=alt.Color("label:N", scale=_ticker_scale(colors), legend=None)))
    chosen = (alt.Chart(alt.NamedData("chosen")).mark_point(clip=True, size=260, filled=False, strokeWidth=2.5,
                                                            shape="circle")
              .encode(x=x, y=y, tooltip=tip,
                      color=alt.Color("kind:N", scale=alt.Scale(domain=["chosen portfolio"], range=["#000000"]),
                                      title="chosen", legend=alt.Legend(orient="right", labelLimit=260))))
    chart = (layers + chosen).resolve_scale(color="independent", shape="independent", strokeDash="independent")
    return _spec(chart.properties(title="Efficient frontier (in-sample; the frontier continues beyond the frame)"))


def weights_path_spec(df, lam_range, colors):
    """03 A5: mean-variance weights against lambda (log axis, exactly the slider's range), in the ticker colours.
    The chosen-lambda marker reads the named dataset "chosen_lambda" (filled in by mark_lambda)."""
    x = alt.X("lambda:Q", scale=alt.Scale(type="log", domain=list(lam_range), nice=False),
              title="risk aversion lambda (log scale)")
    lines = (alt.Chart(df, title="Mean-variance weights against risk aversion (in-sample)").mark_line()
             .encode(x=x, y=alt.Y("weight:Q", axis=alt.Axis(format="%"), title="weight"),
                     color=alt.Color("ticker:N", scale=_ticker_scale(colors), sort=list(colors), title="ticker"),
                     tooltip=["ticker", alt.Tooltip("lambda:Q", format=".4g"),
                              alt.Tooltip("weight:Q", format="+.1%")]))
    zero = alt.Chart(pd.DataFrame({"weight": [0.0]})).mark_rule(color="black", strokeWidth=0.8).encode(y="weight:Q")
    marker = alt.NamedData("chosen_lambda")
    rule = alt.Chart(marker).mark_rule(color=GREY, strokeDash=[5, 4], strokeWidth=1.5).encode(x="lambda:Q")
    txt = (alt.Chart(marker).mark_text(align="left", dx=5, color=GREY, baseline="top")
           .encode(x="lambda:Q", y=alt.value(4), text="label:N"))
    return _spec(lines + zero + rule + txt)


def heatmap_spec(df, x, y, value, title, fmt, x_sort, y_sort, symmetric_max=None, dark_above=0.6):
    """Annotated diverging heatmap (blue negative, red positive), centred on zero.

    symmetric_max: a fixed colour range [-max, max] (e.g. 1 for correlations); None lets the scale follow the data,
    with its midpoint at zero. dark_above: cells with |value| above it get white text (they are dark).
    """
    base = alt.Chart(df, title=title).encode(x=alt.X(f"{x}:N", sort=x_sort, title=x.strip()),
                                             y=alt.Y(f"{y}:N", sort=y_sort, title=y.strip()))
    scale = (alt.Scale(scheme="redblue", reverse=True, domainMid=0) if symmetric_max is None else
             alt.Scale(scheme="redblue", reverse=True, domain=[-symmetric_max, symmetric_max]))
    rect = base.mark_rect().encode(color=alt.Color(f"{value}:Q", title=value, scale=scale),
                                   tooltip=[x, y, alt.Tooltip(f"{value}:Q", format=fmt)])
    text = base.mark_text(fontSize=11).encode(
        text=alt.Text(f"{value}:Q", format=fmt),
        color=alt.condition(f"abs(datum['{value}']) > {dark_above}", alt.value("white"), alt.value("black")))
    return _spec(rect + text)


def exposures_spec(achieved, target, label="achieved B w (in-sample)",
                   title="Factor exposures: achieved B w vs target e_k (in-sample)"):
    """Achieved (or realised) exposures against the target e_k, per factor; every bar is labelled with its value,
    so a zero exposure reads 0.00 instead of looking missing."""
    df = pd.concat([pd.DataFrame({"factor": target.index, "exposure": target.to_numpy(), "which": "target e_k"}),
                    pd.DataFrame({"factor": achieved.index, "exposure": achieved.to_numpy(), "which": label})],
                   ignore_index=True)
    base = alt.Chart(df, title=title).encode(
        x=alt.X("factor:N", sort=list(target.index), title="factor"),
        xOffset=alt.XOffset("which:N", sort=["target e_k", label]),
        y=alt.Y("exposure:Q", title="exposure"))
    bars = base.mark_bar().encode(
        color=alt.Color("which:N", scale=alt.Scale(domain=["target e_k", label], range=[ORANGE, BLUE]), title=None,
                        legend=alt.Legend(orient="bottom", labelLimit=320)),
        tooltip=["factor", "which", alt.Tooltip("exposure:Q", format="+.4f")])
    # display only: values below the shown precision print as +0.00 (not -0.00)
    labelled = base.transform_calculate(shown="abs(datum.exposure) < 0.005 ? 0 : datum.exposure")
    above = (labelled.transform_filter("datum.shown >= 0").mark_text(baseline="bottom", dy=-3, fontSize=11)
             .encode(text=alt.Text("shown:Q", format="+.2f"), detail="which:N"))
    below = (labelled.transform_filter("datum.shown < 0").mark_text(baseline="top", dy=3, fontSize=11)
             .encode(text=alt.Text("shown:Q", format="+.2f"), detail="which:N"))
    zero = alt.Chart(pd.DataFrame({"exposure": [0.0]})).mark_rule(color="black", strokeWidth=0.8).encode(y="exposure:Q")
    return _spec(bars + above + below + zero)


def growth_spec(df, target):
    """04 A7: growth of 1 for the portfolio, the target factor and the portfolio minus its weighted intercept."""
    names = list(df["series"].unique())
    return _spec(alt.Chart(df, title=f"Growth of 1: portfolio vs {target} (in-sample)").mark_line(strokeWidth=1.4)
                 .encode(x=alt.X("date:T", title="date"), y=alt.Y("value of 1:Q", title="value of 1 invested"),
                         color=alt.Color("series:N", sort=names, scale=alt.Scale(domain=names,
                                                                                 range=[BLUE, ORANGE, BLUE]),
                                         title=None, legend=alt.Legend(orient="bottom", labelLimit=400)),
                         strokeDash=alt.StrokeDash("series:N", sort=names,
                                                   scale=alt.Scale(domain=names, range=[[1, 0], [1, 0], [6, 4]]),
                                                   legend=None),
                         tooltip=["series", "date:T", alt.Tooltip("value of 1:Q", format=".3f")]))


def backtest_growth_spec(df, ruins, names):
    """05 A9: growth of 1 (stops at zero; an x marks ruin) for the portfolio and its benchmark, out-of-sample."""
    color = alt.Color("series:N", scale=alt.Scale(domain=names, range=[BLUE, ORANGE]), title=None,
                      legend=alt.Legend(orient="bottom", labelLimit=320))
    lines = (alt.Chart(df, title="Growth of 1 (out-of-sample)").mark_line(strokeWidth=1.4)
             .encode(x=alt.X("date:T", title="date"), y=alt.Y("value of 1:Q", title="value of 1"), color=color,
                     tooltip=["series", "date:T", alt.Tooltip("value of 1:Q", format=".3f")]))
    one = alt.Chart(pd.DataFrame({"value of 1": [1.0]})).mark_rule(color="black", strokeDash=[4, 3],
                                                                    strokeWidth=0.8).encode(y="value of 1:Q")
    layers = lines + one
    if len(ruins):
        layers = layers + (alt.Chart(ruins).mark_point(shape="cross", size=200, filled=True, strokeWidth=2)
                           .encode(x="date:T", y="value of 1:Q", color=color,
                                   tooltip=["series", alt.Tooltip("date:T", title="ruined on")]))
    return _spec(layers)


def backtest_drawdown_spec(df, names):
    """05 A9: drawdown from the previous peak (-100% from a ruin on), out-of-sample."""
    return _spec(alt.Chart(df, title="Drawdown from the previous peak (out-of-sample)").mark_line(strokeWidth=1.2)
                 .encode(x=alt.X("date:T", title="date"),
                         y=alt.Y("drawdown:Q", axis=alt.Axis(format="%"), title="drawdown"),
                         color=alt.Color("series:N", scale=alt.Scale(domain=names, range=[BLUE, ORANGE]), title=None,
                                         legend=alt.Legend(orient="bottom", labelLimit=320)),
                         tooltip=["series", "date:T", alt.Tooltip("drawdown:Q", format=".1%")]))


def predicted_realised_spec(df, what, title):
    """05 A4/A5: realised against predicted per holding period, with the realised = predicted line."""
    pred, real = f"predicted {what}", f"realised {what}"
    df = df[[pred, real]].dropna()
    lo = min(min(df[pred]), min(df[real]), 0.0)                # display range of the 45-degree line
    hi = max(max(df[pred]), max(df[real]))
    line = pd.DataFrame({pred: [lo, hi], real: [lo, hi]})
    pts = (alt.Chart(df.reset_index(), title=f"{title} (annualised)").mark_point(filled=True, size=50, color=BLUE)
           .encode(x=alt.X(f"{pred}:Q", axis=alt.Axis(format="%"), title="predicted (training window)"),
                   y=alt.Y(f"{real}:Q", axis=alt.Axis(format="%"), title="realised (next holding period)"),
                   tooltip=[alt.Tooltip("test start:T"), alt.Tooltip(f"{pred}:Q", format=".1%"),
                            alt.Tooltip(f"{real}:Q", format=".1%")]))
    diag = alt.Chart(line).mark_line(color="black", strokeDash=[5, 4], strokeWidth=1).encode(x=f"{pred}:Q",
                                                                                           y=f"{real}:Q")
    return _spec(pts + diag)


def predicted_realised_time_spec(df, what, title):
    """05 A4: predicted and realised values per holding period, through time."""
    long = (df[[f"predicted {what}", f"realised {what}"]].reset_index()
            .melt(id_vars="test start", var_name="series", value_name=what))
    names = [f"predicted {what}", f"realised {what}"]
    return _spec(alt.Chart(long, title=title).mark_line(point=True, strokeWidth=1.3)
                 .encode(x=alt.X("test start:T", title="first day of the holding period"),
                         y=alt.Y(f"{what}:Q", axis=alt.Axis(format="%"), title=f"{what} (annualised)"),
                         color=alt.Color("series:N", scale=alt.Scale(domain=names, range=[BLUE, ORANGE]), title=None,
                                         legend=alt.Legend(orient="bottom")),
                         tooltip=["series", "test start:T", alt.Tooltip(f"{what}:Q", format=".1%")]))


# ======================================================================== backtest tables and frames (display only)
BACKTEST_COLUMNS = ["ann. return (arith.)", "geometric return", "volatility", "Sharpe", "max drawdown", "avg turnover",
                    "avg gross exposure"]


def backtest_frame(rows, sharpe_label):
    """The summary rows as a table: geometric return shown as "ruined" where the strategy was ruined."""
    df = pd.DataFrame(rows).T
    for c in BACKTEST_COLUMNS:
        if c != "geometric return":
            df[c] = pd.to_numeric(df[c]).astype(float)          # numeric columns, so a missing value shows as "-"
    df["geometric return"] = ["ruined" if r else g for g, r in zip(df["geometric return"], df["ruined"])]
    return df[BACKTEST_COLUMNS].rename(columns={"Sharpe": sharpe_label})


def backtest_table(rows, sharpe_label):
    df = backtest_frame(rows, sharpe_label)
    pct = lambda fmt: (lambda x: "-" if x is None or not isinstance(x, (int, float)) or x != x else format(x, fmt))
    fmt = {"ann. return (arith.)": pct("+.2%"), "volatility": pct(".2%"), sharpe_label: pct(".2f"),
           "max drawdown": pct(".1%"), "avg turnover": pct(".2f"), "avg gross exposure": pct(".2f"),
           "geometric return": lambda x: x if isinstance(x, str) else pct("+.2%")(x)}
    # placeholder: the text for values that are not defined (turnover in-sample, gross exposure of a factor)
    st.dataframe(df.style.format(fmt), width="stretch", placeholder="-")
    return df


def backtest_frames(growth, dates):
    """{series: (growth, drawdown, ruin position)} -> long tables for the growth and drawdown charts, and the ruins."""
    g = pd.concat([pd.DataFrame({"date": dates, "value of 1": v[0], "series": k}) for k, v in growth.items()],
                  ignore_index=True)
    d = pd.concat([pd.DataFrame({"date": dates, "drawdown": v[1], "series": k}) for k, v in growth.items()],
                  ignore_index=True)
    ruins = pd.DataFrame([{"date": dates[v[2]], "value of 1": 0.0, "series": k} for k, v in growth.items()
                          if v[2] is not None], columns=["date", "value of 1", "series"])
    return g, d, ruins


def tracking_table(d, target):
    df = pd.DataFrame({"out-of-sample": [d["tracking error"], d["correlation"]],
                       "in-sample (whole-sample portfolio)": [d["tracking error (in-sample)"],
                                                              d["correlation (in-sample)"]]},
                      index=[f"tracking error vs {target} (annualised)", f"correlation with {target}"])
    st.dataframe(df.style.format("{:.2%}", subset=pd.IndexSlice[df.index[0], :])
                 .format("{:.3f}", subset=pd.IndexSlice[df.index[1], :]), width="stretch")
    return df


def attribution_tables(d):
    """05 A6: the factor part per factor and the stock-specific part per stock, with their totals, and the cash
    part (the remainder of capital at RF); the three totals add up to the portfolio's return."""
    st.markdown(f"Total factor part {d['factor part total']:+.2%} + total stock-specific part "
                f"{d['stock-specific total']:+.2%} + cash part (remainder at RF) {d['cash part']:+.2%} = portfolio "
                f"return {d['portfolio return']:+.2%}.")
    c1, c2 = st.columns(2)
    f = d["factor part"].to_frame("factor part (annualised)")
    f.loc["Total factor part"] = d["factor part total"]
    s_ = d["stock-specific part"].to_frame("stock-specific part (annualised)")
    s_.loc["Total stock-specific part"] = d["stock-specific total"]
    with c1:
        st.dataframe(f.rename_axis("factor").reset_index().style.format({"factor part (annualised)": "{:+.2%}"}),
                     width="stretch", hide_index=True)
    with c2:
        st.dataframe(s_.rename_axis("stock").reset_index()
                     .style.format({"stock-specific part (annualised)": "{:+.2%}"}), width="stretch", hide_index=True)
    return f, s_
