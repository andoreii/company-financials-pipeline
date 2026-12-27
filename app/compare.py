import pandas as pd
import streamlit as st

from common import day, growth, line_chart, load, money, money_change, percent, points, ratio

ROWS = [
    ("period_end", "Fiscal year ended", day),
    ("revenue", "Revenue", money),
    ("revenue_growth", "Sales growth", growth),
    ("gross_margin", "Gross margin", percent),
    ("operating_margin", "Operating margin", percent),
    ("operating_margin_change", "Operating margin change", points),
    ("net_margin", "Net margin", percent),
    ("net_income", "Net income", money),
    ("free_cash_flow", "Free cash flow", money),
    ("debt", "Debt", money),
    ("debt_change", "Debt change", money_change),
    ("debt_to_equity", "Debt to equity", ratio),
]
# these are changes between two years, too jumpy to be useful as lines
CHARTS = {col: (name, show) for col, name, show in ROWS if col not in (
    "period_end", "operating_margin_change", "debt_change",
)}

companies = load("mart_screener").sort_values("name", key=lambda s: s.str.lower()).set_index("ticker")

st.title("Compare companies")
picks = st.multiselect(
    "Pick 2 to 4 companies", companies.index, default=list(companies["revenue"].nlargest(2).index),
    max_selections=4, select_all=False, filter_mode="contains", key="compare", persist_state="session",
    format_func=lambda t: f"{companies['name'][t]} ({t})",
)
if len(picks) < 2:
    st.info("Pick at least two companies.")
    st.stop()

st.subheader("Latest fiscal year")
table = pd.DataFrame(
    {t: [show(companies[col][t]).replace("$", "\\$") for col, _, show in ROWS] for t in picks},
    index=[name for _, name, _ in ROWS],
)
st.table(table)
st.caption(
    "\"Not reported\" means the number wasn't found in the filing, it does not mean zero. "
    "\"n/a\" means it can't be worked out because something it needs is missing, or because equity is negative."
)

st.subheader("Over the years")
measure = st.selectbox(
    "Measure", list(CHARTS), format_func=lambda m: CHARTS[m][0], key="measure", persist_state="session"
)
years = load("mart_yearly")
rows = pd.concat([years[years["ticker"] == t] for t in picks])
rows = pd.DataFrame({"date": rows["period_end"], "series": rows["ticker"], "value": rows[measure]})
line_chart(rows, CHARTS[measure][1])

empty = [t for t in picks if rows[rows["series"] == t]["value"].isna().all()]
if empty:
    st.write(f"Not reported in any year: {', '.join(empty)}.")
st.caption(
    "Fiscal years end in different months, so each point sits on the real end date. "
    "A break in a line means that year is missing."
)
