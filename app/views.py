"""Tables and charts for each tab. Display only: every number shown is computed by the `portfolio` library."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from messages import explain_warning

RED = "color: #d62728; font-weight: 600"


def _red_shorts(df, col):
    """Styler function: colour the rows whose value in `col` is negative (a short position)."""
    return lambda row: [RED if row[col] < 0 else ""] * len(row)


def banner(requested, used, returns, warn_msgs):
    """Tickers used, dropped tickers with the reason, and the date range actually used."""
    dropped = [t for t in requested if t not in used]
    c1, c2, c3 = st.columns([3, 2, 2])
    c1.markdown("**Tickers used:** " + ", ".join(used))
    c2.markdown(f"**Period used:** {returns.index[0].date()} to {returns.index[-1].date()}")
    c3.markdown(f"**Trading days of returns:** {len(returns)}")
    for t in dropped:
        why = next((explain_warning(m) for m in warn_msgs if f"'{t}'" in m), "no usable price data")
        st.warning(f"Dropped {t}: {why}")
    for m in warn_msgs:
        if not any(f"'{t}'" in m for t in dropped):
            st.warning(explain_warning(m))


def weights_chart(weights, title):
    """Horizontal bar chart of the weights, longest bar first, shorts in red."""
    df = weights.rename("weight").rename_axis("ticker").reset_index()
    df["position"] = ["short" if v < 0 else "long" for v in df["weight"]]
    chart = (alt.Chart(df, title=title).mark_bar()
             .encode(x=alt.X("weight:Q", axis=alt.Axis(format="%"), title="weight (fraction of capital)"),
                     y=alt.Y("ticker:N", sort="-x", title="ticker", axis=alt.Axis(labelOverlap=False)),
                     color=alt.Color("position:N", scale=alt.Scale(domain=["long", "short"],
                                                                   range=["#1f77b4", "#d62728"]), title="position"),
                     tooltip=["ticker", alt.Tooltip("weight:Q", format="+.2%")])
             )
    st.altair_chart(chart, width="stretch", height=max(220, 34 * len(df)))       # one readable row per ticker


def weights_table(weights):
    """Weights sorted from largest to smallest, shorts in red; the values stay numeric (fractions)."""
    t = weights.sort_values(ascending=False).to_frame("weight")
    t["position"] = ["short" if v < 0 else "long" for v in t["weight"]]
    st.dataframe(t.style.apply(_red_shorts(t, "weight"), axis=1).format({"weight": "{:+.2%}"}),
                 width="stretch")
    return t


def weightage_view(table):
    """The library's stocks-plus-cash table for the minimum-norm portfolio (shorts in red)."""
    dollars = table.columns[1]
    table = table.rename_axis("holding").reset_index()        # a real column, so "Cash (T-bills at RF)" is not clipped
    st.dataframe(table.style.apply(lambda row: [RED if row["position"] == "short" else ""] * len(row), axis=1)
                 .format({"weight (% of capital)": "{:+.2%}", dollars: "{:+,.0f}"}), width="stretch",
                 hide_index=True)


def allocation_view(positions, cash, capital, price_date, last_available, whole_shares, warn_msgs):
    """Share counts at the adjusted close on `price_date`, with leftover cash and any rounding warning."""
    st.subheader(f"Shares at the adjusted close on {price_date.date()}")
    if price_date < last_available:
        st.info("The end date is before the last available trading day. Adjusted prices fold in later dividends "
                "and splits, so these share counts are approximate.")
    for m in warn_msgs:
        st.warning(explain_warning(m))
    show = positions.sort_values("value", ascending=False)
    fmt = {"target weight": "{:+.2%}", "price": "{:,.2f}", "shares": "{:,.0f}" if whole_shares else "{:,.4f}",
           "value": "{:+,.2f}", "weight": "{:+.2%}"}
    st.dataframe(show.style.apply(_red_shorts(show, "shares"), axis=1).format(fmt), width="stretch")
    st.markdown(f"**Leftover cash:** {cash:,.2f} of {capital:,.2f} "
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
