"""OLAP-style analytics layer for the Superstore BI dashboard.

Pure pandas functions (no Streamlit imports) so they are easy to test:
    Slice / Dice  -> apply_filters
    Roll-Up       -> monthly_trend, summarize
    Drill-Down    -> subcategory_summary, state_summary
    Pivot         -> pivot_cube
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).parent / "data" / "superstore.csv"

STATE_ABBR = {
    "Alabama": "AL", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
    "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME",
    "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
    "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH",
    "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH",
    "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
    "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY",
}


def load_data(path: Path = DATA_PATH) -> pd.DataFrame:
    """Read the CSV, parse dates and add helper columns."""
    df = pd.read_csv(path, parse_dates=["Order Date", "Ship Date"])
    df["Year"] = df["Order Date"].dt.year
    df["YearMonth"] = df["Order Date"].dt.to_period("M").dt.to_timestamp()
    df["State Code"] = df["State"].map(STATE_ABBR)
    df["Discount Band"] = pd.cut(
        df["Discount"],
        bins=[-0.01, 0.0, 0.2, 0.4, 1.0],
        labels=["No discount", "1-20%", "21-40%", "Over 40%"],
    )
    return df


# --------------------------------------------------------------------------
# Slice & Dice
# --------------------------------------------------------------------------
def apply_filters(
    df: pd.DataFrame,
    start,
    end,
    regions,
    segments,
    categories,
    ship_modes=None,
) -> pd.DataFrame:
    mask = (
        (df["Order Date"] >= pd.Timestamp(start))
        & (df["Order Date"] <= pd.Timestamp(end))
        & df["Region"].isin(regions)
        & df["Segment"].isin(segments)
        & df["Category"].isin(categories)
    )
    if ship_modes is not None:
        mask &= df["Ship Mode"].isin(ship_modes)
    return df[mask]


def previous_period(df, start, end, regions, segments, categories, ship_modes=None):
    """Same filters, but for the equally long window right before `start`.

    Returns None when the earlier window falls before the first order date.
    """
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    length = end - start + pd.Timedelta(days=1)
    prev_start, prev_end = start - length, start - pd.Timedelta(days=1)
    if prev_start < df["Order Date"].min():
        return None
    prev = apply_filters(df, prev_start, prev_end, regions, segments, categories, ship_modes)
    return prev if not prev.empty else None


# --------------------------------------------------------------------------
# KPIs
# --------------------------------------------------------------------------
def kpis(df: pd.DataFrame) -> dict:
    sales = float(df["Sales"].sum())
    profit = float(df["Profit"].sum())
    return {
        "sales": sales,
        "profit": profit,
        "margin": profit / sales * 100 if sales else 0.0,
        "orders": int(df["Order ID"].nunique()),
        "discount": float(df["Discount"].mean() * 100) if len(df) else 0.0,
    }


def pct_change(new: float, old: float):
    return None if not old else (new - old) / abs(old) * 100


# --------------------------------------------------------------------------
# Roll-Up / Drill-Down summaries
# --------------------------------------------------------------------------
def summarize(df: pd.DataFrame, by) -> pd.DataFrame:
    out = df.groupby(by, observed=True, as_index=False).agg(
        Sales=("Sales", "sum"),
        Profit=("Profit", "sum"),
        Quantity=("Quantity", "sum"),
        Orders=("Order ID", "nunique"),
        Avg_Discount=("Discount", "mean"),
    )
    out["Margin"] = out["Profit"] / out["Sales"] * 100
    out["Avg_Discount"] = out["Avg_Discount"] * 100
    return out


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    return summarize(df, "YearMonth").sort_values("YearMonth")


def subcategory_summary(df: pd.DataFrame) -> pd.DataFrame:
    return summarize(df, ["Category", "Sub-Category"]).sort_values("Sales")


def state_summary(df: pd.DataFrame) -> pd.DataFrame:
    return summarize(df, ["State", "State Code"]).dropna(subset=["State Code"])


def discount_summary(df: pd.DataFrame) -> pd.DataFrame:
    return summarize(df, "Discount Band")


def pivot_cube(df: pd.DataFrame, rows="Region", cols="Category", value="Profit") -> pd.DataFrame:
    return df.pivot_table(values=value, index=rows, columns=cols, aggfunc="sum", observed=True)


def region_scorecard(df: pd.DataFrame, months: int = 12) -> pd.DataFrame:
    """Region table with an inline sparkline (list of monthly sales)."""
    card = summarize(df, "Region").sort_values("Sales", ascending=False)
    all_months = pd.date_range(df["YearMonth"].min(), df["YearMonth"].max(), freq="MS")
    spark = (
        df.groupby(["Region", "YearMonth"])["Sales"].sum().unstack("Region")
        .reindex(all_months).fillna(0.0).tail(months)
    )
    card["Monthly_Trend"] = card["Region"].map(lambda r: spark[r].round(0).tolist())
    return card


# --------------------------------------------------------------------------
# Automated insight engine (rule-based, like the if/elif/else of Section 3)
# --------------------------------------------------------------------------
def generate_insights(df: pd.DataFrame, margin_target: float) -> list[tuple[str, str]]:
    """Return a list of (level, message); level is success/warning/info."""
    out: list[tuple[str, str]] = []
    k = kpis(df)

    if k["margin"] < margin_target:
        out.append(("warning",
            f"Action needed: profit margin is {k['margin']:.1f}%, "
            f"{margin_target - k['margin']:.1f} pts below the {margin_target:.1f}% target."))
    else:
        out.append(("success",
            f"Margin is {k['margin']:.1f}%, "
            f"{k['margin'] - margin_target:.1f} pts above the {margin_target:.1f}% target."))

    sub = summarize(df, "Sub-Category")
    losers = sub[sub["Profit"] < 0].sort_values("Profit")
    if not losers.empty:
        names = ", ".join(losers["Sub-Category"].head(3))
        out.append(("warning",
            f"{len(losers)} sub-categories lose money (total ${-losers['Profit'].sum():,.0f}). "
            f"Worst: {names}."))
    else:
        out.append(("success", "Every sub-category in this view is profitable."))

    heavy = df[df["Discount"] > 0.30]
    if not heavy.empty and heavy["Profit"].sum() < 0:
        share = heavy["Sales"].sum() / df["Sales"].sum() * 100
        out.append(("warning",
            f"Orders with discounts above 30% make up {share:.0f}% of sales "
            f"but lose ${-heavy['Profit'].sum():,.0f}."))

    reg = summarize(df, "Region").sort_values("Sales", ascending=False)
    top = reg.iloc[0]
    share = top["Sales"] / reg["Sales"].sum() * 100
    out.append(("info",
        f"Top region: {top['Region']} with ${top['Sales']:,.0f} in sales "
        f"({share:.0f}% share) at a {top['Margin']:.1f}% margin."))

    states = summarize(df, "State")
    bad = states[states["Profit"] < 0].sort_values("Profit")
    if not bad.empty:
        w = bad.iloc[0]
        out.append(("warning",
            f"Biggest loss-making state: {w['State']} (loss of ${-w['Profit']:,.0f} on ${w['Sales']:,.0f} sales)."))
    return out
