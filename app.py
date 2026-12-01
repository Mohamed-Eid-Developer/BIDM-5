"""Superstore Executive BI Dashboard (BIDM Assignment 3).

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import olap

st.set_page_config(
    page_title="Superstore Executive BI",
    page_icon="📊",
    layout="wide",
)

TEMPLATE = "plotly_dark"
ACCENT = "#14B8A6"
BLUE = "#3B82F6"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
@st.cache_data  # reads the CSV once; filter clicks stay fast
def get_data() -> pd.DataFrame:
    return olap.load_data()


def show_chart(fig: go.Figure) -> None:
    """Render a Plotly figure full-width (works on old and new Streamlit)."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=50, b=10),
    )
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:
        st.plotly_chart(fig, use_container_width=True)


def show_table(data: pd.DataFrame, **kwargs) -> None:
    try:
        st.dataframe(data, width="stretch", hide_index=True, **kwargs)
    except TypeError:
        st.dataframe(data, use_container_width=True, hide_index=True, **kwargs)


def money(x: float) -> str:
    if abs(x) >= 1_000_000:
        return f"${x / 1_000_000:.2f}M"
    if abs(x) >= 1_000:
        return f"${x / 1_000:.1f}K"
    return f"${x:,.0f}"


def pct_delta(new: float, old: float | None) -> str | None:
    if old is None or not old:
        return None
    return f"{olap.pct_change(new, old):+.1f}% vs prev. period"


# --------------------------------------------------------------------------
# Load data + sidebar filters (Slice & Dice)
# --------------------------------------------------------------------------
df = get_data()
min_date = df["Order Date"].min().date()
max_date = df["Order Date"].max().date()
default_start = max(min_date, pd.Timestamp(max_date.year, 1, 1).date())

st.sidebar.title("🎛️ Filters")
st.sidebar.caption("Slice & dice the sales cube")

date_range = st.sidebar.date_input(
    "Order date range",
    value=(default_start, max_date),
    min_value=min_date,
    max_value=max_date,
    help="KPI deltas compare against the equally long period right before this range.",
)
regions = st.sidebar.multiselect(
    "Region", sorted(df["Region"].unique()), default=sorted(df["Region"].unique())
)
segments = st.sidebar.multiselect(
    "Customer segment", sorted(df["Segment"].unique()), default=sorted(df["Segment"].unique())
)
categories = st.sidebar.multiselect(
    "Category", sorted(df["Category"].unique()), default=sorted(df["Category"].unique())
)
ship_modes = st.sidebar.multiselect(
    "Ship mode", sorted(df["Ship Mode"].unique()), default=sorted(df["Ship Mode"].unique())
)
margin_target = st.sidebar.number_input(
    "Profit margin target (%)", min_value=0.0, max_value=50.0, value=12.0, step=0.5
)

# A half-selected date range (user still picking the end date) returns 1 value.
if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.info("Pick both a start and an end date in the sidebar to continue.")
    st.stop()
start, end = date_range

filtered = olap.apply_filters(df, start, end, regions, segments, categories, ship_modes)

# Guard against empty filters: no tracebacks for the user.
if filtered.empty:
    st.title("📊 Superstore Executive BI Dashboard")
    st.warning("No orders match the current filters. Widen the date range or re-select a filter value.")
    st.stop()

previous = olap.previous_period(df, start, end, regions, segments, categories, ship_modes)

# --------------------------------------------------------------------------
# Header + KPI cards
# --------------------------------------------------------------------------
st.title("📊 Superstore Executive BI Dashboard")
st.caption(
    f"{start:%d %b %Y} → {end:%d %b %Y} · {len(filtered):,} order lines · "
    f"{filtered['Order ID'].nunique():,} orders"
)

cur = olap.kpis(filtered)
prev = olap.kpis(previous) if previous is not None else None

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Sales", money(cur["sales"]), pct_delta(cur["sales"], prev["sales"] if prev else None))
c2.metric("Net Profit", money(cur["profit"]), pct_delta(cur["profit"], prev["profit"] if prev else None))
margin_delta = (
    f"{cur['margin'] - prev['margin']:+.1f} pts vs prev. period"
    if prev
    else f"{cur['margin'] - margin_target:+.1f} pts vs target"
)
c3.metric("Profit Margin", f"{cur['margin']:.1f}%", margin_delta)
c4.metric("Orders", f"{cur['orders']:,}", pct_delta(cur["orders"], prev["orders"] if prev else None))
c5.metric(
    "Avg Discount",
    f"{cur['discount']:.1f}%",
    f"{cur['discount'] - prev['discount']:+.1f} pts vs prev. period" if prev else None,
    delta_color="inverse",  # a higher discount is bad news
)
if prev is None:
    st.caption("No earlier period available for comparison, so the margin card is compared to your target.")

# --------------------------------------------------------------------------
# Automated insight callouts
# --------------------------------------------------------------------------
st.subheader("💡 Automated Insights")
for level, message in olap.generate_insights(filtered, margin_target):
    getattr(st, level)(message)

# --------------------------------------------------------------------------
# Tabs
# --------------------------------------------------------------------------
tab_overview, tab_drill, tab_rel, tab_score = st.tabs(
    ["📈 Overview", "🔎 Drill-Down", "🎯 Discount & Profit", "🏆 Scorecard & Data"]
)

# ---- Tab 1: trend + ranked comparison -------------------------------------
with tab_overview:
    monthly = olap.monthly_trend(filtered)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=monthly["YearMonth"], y=monthly["Sales"], name="Sales ($)", marker_color=BLUE),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=monthly["YearMonth"], y=monthly["Margin"], name="Margin %",
            mode="lines+markers", line=dict(color="#10B981", width=3),
        ),
        secondary_y=True,
    )
    fig.add_hline(
        y=margin_target, line_dash="dot", line_color="#F59E0B",
        annotation_text="Target", secondary_y=True,
    )
    fig.update_layout(
        title="Is growth profitable every month? Sales (bars) vs. Margin % (line)",
        template=TEMPLATE, hovermode="x unified",
        legend=dict(orientation="h", y=-0.15),
    )
    fig.update_yaxes(title_text="Sales ($)", secondary_y=False)
    fig.update_yaxes(title_text="Margin (%)", secondary_y=True)
    show_chart(fig)

    sub = olap.subcategory_summary(filtered)
    fig = px.bar(
        sub, x="Sales", y="Sub-Category", orientation="h",
        color="Margin", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
        text_auto=".3s", template=TEMPLATE,
        hover_data={"Profit": ":,.0f", "Margin": ":.1f", "Quantity": True},
        title="Which sub-categories drive scale vs. margin? (bar color = margin %)",
    )
    fig.update_layout(height=520, yaxis_title=None)
    show_chart(fig)

# ---- Tab 2: drill-down ------------------------------------------------------
with tab_drill:
    drill = olap.summarize(filtered, ["Region", "Category", "Sub-Category"])
    fig = px.sunburst(
        drill, path=["Region", "Category", "Sub-Category"], values="Sales",
        color="Margin", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
        template=TEMPLATE,
        title="Click to drill: Region → Category → Sub-Category (size = sales, color = margin %)",
    )
    fig.update_layout(height=600)
    show_chart(fig)

    states = olap.state_summary(filtered)
    if not states.empty:
        fig = px.choropleth(
            states, locations="State Code", locationmode="USA-states", scope="usa",
            color="Profit", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
            hover_name="State", hover_data={"State Code": False, "Sales": ":,.0f", "Margin": ":.1f"},
            template=TEMPLATE, title="Profit by state (red = loss-making)",
        )
        fig.update_layout(height=500)
        show_chart(fig)

    st.markdown("**Pivot: Profit by Region × Category**")
    cube = olap.pivot_cube(filtered, "Region", "Category", "Profit").round(0)
    st.dataframe(cube.style.format("${:,.0f}"))

# ---- Tab 3: relationship -----------------------------------------------------
with tab_rel:
    per_sub = olap.summarize(filtered, ["Category", "Sub-Category"])
    # OLS needs a few points; skip the trendline for tiny slices.
    trend_args = (
        dict(trendline="ols", trendline_scope="overall", trendline_color_override="#F59E0B")
        if len(per_sub) >= 3
        else {}
    )
    fig = px.scatter(
        per_sub, x="Avg_Discount", y="Margin", size="Sales", color="Category",
        hover_name="Sub-Category", size_max=45, template=TEMPLATE,
        **trend_args,
        labels={"Avg_Discount": "Average discount (%)", "Margin": "Profit margin (%)"},
        title="Does discounting destroy margin? (bubble = sales, line = OLS trend)",
    )
    fig.add_hline(y=0, line_dash="dot", line_color="#EF4444")
    show_chart(fig)

    bands = olap.discount_summary(filtered)
    fig = px.bar(
        bands, x="Discount Band", y="Profit", color="Margin",
        color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
        text_auto=".3s", template=TEMPLATE,
        title="Profit by discount band",
    )
    show_chart(fig)

# ---- Tab 4: scorecard + data export -----------------------------------------
with tab_score:
    st.markdown("**Regional scorecard**")
    card = olap.region_scorecard(filtered)
    show_table(
        card[["Region", "Sales", "Profit", "Margin", "Orders", "Monthly_Trend"]],
        column_config={
            "Sales": st.column_config.ProgressColumn(
                "Sales ($)", format="$%.0f", min_value=0, max_value=float(card["Sales"].max())
            ),
            "Profit": st.column_config.NumberColumn("Profit ($)", format="$%.0f"),
            "Margin": st.column_config.NumberColumn("Margin (%)", format="%.1f"),
            "Monthly_Trend": st.column_config.LineChartColumn("Monthly sales trend"),
        },
    )

    st.markdown("**Top 10 products by profit** and **bottom 10**")
    prod = olap.summarize(filtered, "Product Name").sort_values("Profit")
    left, right = st.columns(2)
    with left:
        show_table(prod.tail(10).iloc[::-1][["Product Name", "Sales", "Profit"]])
    with right:
        show_table(prod.head(10)[["Product Name", "Sales", "Profit"]])

    st.markdown("**Filtered order lines**")
    show_columns = [
        "Order ID", "Order Date", "Region", "State", "Segment", "Category",
        "Sub-Category", "Product Name", "Sales", "Quantity", "Discount", "Profit",
    ]
    show_table(filtered[show_columns].sort_values("Order Date", ascending=False).head(500))
    st.caption("Showing the latest 500 rows. The download below includes every filtered row.")
    st.download_button(
        "⬇️ Download filtered data (CSV)",
        data=filtered[show_columns].to_csv(index=False).encode("utf-8"),
        file_name="superstore_filtered.csv",
        mime="text/csv",
    )
