# 📊 Superstore Executive BI Dashboard

An interactive Business Intelligence dashboard built with **Streamlit** and **Plotly** on the classic *Sample Superstore* retail dataset (9,994 order lines, Jan 2014 – Dec 2017, USA). It was built for **BIDM Assignment 3** and lets an executive slice, dice and drill into sales and profit without touching any code.

🔗 **Live app:** `<PASTE-YOUR-STREAMLIT-URL-HERE>`

## Screenshots

| Overview | Drill-Down |
|---|---|
| ![Overview](photo/p1.jpg) | ![Drill-down](photo/p2.jpg) |

> Add your own screenshots to a `screenshots/` folder after you run the app.

## Features

- **5 sidebar filters** – date range, region, segment, category, ship mode (plus an editable margin target). Empty selections show a friendly warning instead of an error.
- **5 KPI cards** – Sales, Profit, Margin, Orders, Avg Discount, each with a delta against the previous period of the same length (or against the target when no earlier period exists).
- **Interactive Plotly visuals**
  - Dual-axis trend: monthly sales (bars) vs. profit margin % (line) with a target line
  - Ranked sub-category bar colored by margin
  - Sunburst drill-down: Region → Category → Sub-Category
  - Profit choropleth map by US state
  - Bubble scatter of discount vs. margin with an OLS trendline
  - Profit by discount band
- **Automated insight engine** – rule-based callouts (margin vs. target, loss-making sub-categories, heavy-discount losses, top region, worst state).
- **Regional scorecard** with progress bars and inline sparklines, plus top/bottom products.
- **Filtered CSV download.**

## OLAP operations in the app

| OLAP operation | Where it appears |
|---|---|
| Slice / Dice | Sidebar filters (`olap.apply_filters`) |
| Roll-Up | Monthly trend, KPI cards (`olap.monthly_trend`, `olap.kpis`) |
| Drill-Down | Sunburst and state map (`olap.summarize`, `olap.state_summary`) |
| Pivot | Region × Category profit table (`olap.pivot_cube`) |

The design follows a **HOLAP** pattern: KPIs and summaries are aggregated from a cached dataframe, while the data table exposes the raw order lines.

## Project structure

```
app.py                  Streamlit dashboard (UI)
olap.py                 Pure-pandas analytics layer (filters, KPIs, summaries, insights)
data/superstore.csv     Cleaned dataset (UTF-8, ISO dates)
requirements.txt        Dependencies
.streamlit/config.toml  Dark theme
.gitignore
```

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Key business findings (all years, all filters)

- **Discounts above 20% destroy profit.** Orders with 21–40% discount lose about 15% of their sales value, and orders above 40% lose about 77%, while undiscounted orders earn a 29.5% margin.
- **Three sub-categories lose money:** Tables (-$17.7K), Bookcases (-$3.5K) and Supplies (-$1.2K). Tables alone brings in $207K in sales at a -8.6% margin.
- **Regional gap:** the West earns a 14.9% margin and the East 13.5%, while the Central region earns only 7.9%. Texas, Ohio, Pennsylvania and Illinois are the biggest loss-making states.

## 3 actionable recommendations

1. **Cap discounts at 20%.** Anything above that is loss-making on average, so require manager approval for discounts over 20% and stop 40%+ discounts entirely. This is the single biggest lever on margin.
2. **Fix or reprice Tables and Bookcases.** Review supplier cost and the discounts applied to these two lines (Tables shows a -8.6% margin), or reduce their promotion. Consider dropping the worst-performing products listed in the dashboard's bottom-10 table.
3. **Run a Central-region turnaround.** Central has the lowest margin (7.9%) and several of the worst states (Texas, Illinois). Audit discounting and shipping costs there and set a regional margin target in line with the West and East.

## Data source

*Sample – Superstore* (Tableau sample dataset), provided with the course. Fields include order and ship dates, customer segment, region/state, product category, sales, quantity, discount and profit.
