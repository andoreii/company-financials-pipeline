import pandas as pd
import streamlit as st

from common import day, growth, line_chart, load, money, money_change, percent, points, ratio

MEASURES = {
    "revenue": "Revenue",
    "gross_profit": "Gross profit",
    "operating_income": "Operating income",
    "net_income": "Net income",
    "operating_cash_flow": "Operating cash flow",
    "capital_spending": "Capital spending",
    "debt": "Debt",
    "cash": "Cash",
    "shareholder_equity": "Shareholder equity",
    "total_assets": "Total assets",
    "total_liabilities": "Total liabilities",
}

companies = load("mart_screener").sort_values("name", key=lambda s: s.str.lower()).set_index("ticker")


def picked_company():
    st.query_params["ticker"] = st.session_state.company


asked = st.query_params.get("ticker", "").upper()
if asked in companies.index:
    st.session_state.company = asked
elif asked:
    st.warning(f"There is no company with the ticker {asked} here.")

ticker = st.selectbox(
    "Company", companies.index, key="company", on_change=picked_company, filter_mode="contains",
    format_func=lambda t: f"{companies['name'][t]} ({t})",
)
latest = companies.loc[ticker]
years = load("mart_yearly", latest["cik"]).sort_values("period_end")
facts = load("fct_financials", latest["cik"]).sort_values("period_end")

st.title(latest["name"])
st.write(f"{ticker} · {latest['industry']} · latest fiscal year ended {day(latest['period_end'])}")

before = years[years["period_end"] == latest["previous_period_end"]]
cash_before = before["free_cash_flow"].iloc[0] if len(before) else None
cash_change = latest["free_cash_flow"] - cash_before if cash_before is not None else None


def number(col, label, value, change, color="normal", help=None):
    change = None if change == "n/a" else change
    col.metric(label, value, change, delta_color=color, border=True, help=help, height="stretch")


margin = latest["operating_margin"]

cols = st.columns(5)
number(cols[0], "Revenue", money(latest["revenue"]), growth(latest["revenue_growth"]))
number(
    cols[1], "Operating margin", "not reported" if pd.isna(margin) else percent(margin),
    points(latest["operating_margin_change"]), help="Operating income divided by revenue.",
)
number(
    cols[2], "Free cash flow", money(latest["free_cash_flow"]), money_change(cash_change),
    help="Operating cash flow minus capital spending.",
)
number(cols[3], "Debt", money(latest["debt"]), money_change(latest["debt_change"]), "inverse")
number(cols[4], "Debt to equity", ratio(latest["debt_to_equity"]), "n/a", help="Debt divided by shareholder equity.")
st.caption("Changes are against the year before. No change is shown when either year is missing.")
if latest["shareholder_equity"] <= 0:
    st.caption("There is no debt to equity because shareholder equity is negative.")


def chart_rows(names):
    rows = years.rename(columns=names).melt("period_end", list(names.values()), "series", "value")
    return rows.rename(columns={"period_end": "date"})


st.subheader("Sales and profit")
quarters = facts[(facts["period_type"] == "quarter") & facts["metric"].isin(["revenue", "net_income"])]
view = "Yearly"
if len(quarters):
    view = st.segmented_control(
        "Period", ["Yearly", "Quarterly"], default="Yearly", required=True, label_visibility="collapsed"
    )
for col, metric in zip(st.columns(2), ["revenue", "net_income"]):
    with col:
        st.markdown(f"**{MEASURES[metric]}**")
        if view == "Yearly":
            line_chart(chart_rows({metric: MEASURES[metric]}), money)
        else:
            rows = quarters[quarters["metric"] == metric]
            rows = pd.DataFrame({
                "date": rows["period_end"], "series": MEASURES[metric], "value": rows["value_latest"],
            })
            line_chart(rows, money, max_gap=130)

st.subheader("Margins")
line_chart(
    chart_rows({
        "gross_margin": "Gross margin", "operating_margin": "Operating margin", "net_margin": "Net margin",
    }),
    percent,
)
left, right = st.columns(2)
with left:
    st.subheader("Free cash flow")
    line_chart(chart_rows({"free_cash_flow": "Free cash flow"}), money)
with right:
    st.subheader("Debt")
    line_chart(chart_rows({"debt": "Debt"}), money)
missing = [MEASURES[m].lower() for m in ["gross_profit", "operating_income", "debt"] if pd.isna(latest[m])]
if missing:
    st.write(f"Not reported in the latest year: {', '.join(missing)}.")
st.caption("A break in a line means that period is missing.")

st.subheader("Where the numbers come from")
a, b = st.columns([1, 2], vertical_alignment="bottom")
metric = a.selectbox("Measure", list(MEASURES), format_func=MEASURES.get)
rows = facts[facts["metric"] == metric]
instant = (rows["period_type"] == "instant").all()
choice = b.segmented_control(
    "Rows", ["Yearly", "Quarterly"], default="Yearly", required=True, label_visibility="collapsed"
)
if instant:
    # balance sheet numbers are for one day, so yearly means the last day of the fiscal year
    if choice == "Yearly":
        rows = rows[rows["period_end"].isin(years["period_end"])]
else:
    rows = rows[rows["period_type"] == ("year" if choice == "Yearly" else "quarter")]


def link(value, accn):
    if pd.isna(value):
        return "not reported"
    folder = accn.replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{latest['cik']}/{folder}/{accn}-index.htm"
    return f"[{money(value)}]({url})".replace("$", "\\$")


if rows.empty:
    st.info(f"{MEASURES[metric]}: not reported for these periods.")
else:
    table = []
    for r in rows.sort_values("period_end", ascending=False).itertuples():
        changed = r.value_latest != r.value_first_reported
        table.append({
            "Period end": day(r.period_end),
            "First reported": link(r.value_first_reported, r.first_accn),
            "Latest": link(r.value_latest, r.latest_accn) if changed else "same",
            "Label in the filing": "calculated, not reported directly" if r.label == "calculated" else r.label,
        })
    st.table(pd.DataFrame(table), hide_index=True)
st.caption(
    "Each number links to the filing it came from. Companies sometimes correct or restate a number later, "
    "and then both values are shown. The charts use the latest one. Fourth quarters are calculated as the "
    "full year minus the first three quarters, and debt is calculated by adding up the debt lines of the balance sheet."
)
