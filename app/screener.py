import streamlit as st

from common import day, growth, load, money, money_change, percent, points, ratio

df = load("mart_screener")

st.title("Stock screener")
st.write("Which US companies are growing sales, improving profit margins and reducing debt?")

# with value=0.0 the box can't be emptied, so the starting value is set here
st.session_state.setdefault("growth", 0.0)

# persist_state keeps the filters when you open a company and come back
with st.container(border=True):
    a, b, c = st.columns(3)
    min_growth = a.number_input(
        "Sales growth of at least (%)", value=None, step=5.0, format="%.1f", placeholder="any",
        key="growth", persist_state="session", help="Leave empty to turn this filter off.",
    )
    industries = a.multiselect(
        "Industry", sorted(df["industry"].unique()), placeholder="all", select_all=False,
        filter_mode="contains", key="industry", persist_state="session",
    )
    min_revenue = b.number_input(
        "Yearly revenue of at least ($ millions)", min_value=0.0, value=None, step=1000.0,
        format="%.0f", placeholder="any", key="revenue", persist_state="session",
    )
    max_ratio = b.number_input(
        "Debt to equity of at most", min_value=0.0, value=None, step=0.5, format="%.2f",
        placeholder="any", key="ratio", persist_state="session",
        help="Debt divided by shareholder equity. There is no ratio when equity is zero or negative.",
    )
    margin_up = c.checkbox("Operating margin improved", value=True, key="margin", persist_state="session")
    debt_down = c.checkbox("Debt went down", value=True, key="debt", persist_state="session")
    no_debt_ok = c.checkbox(
        "Include companies that don't report any debt", key="no_debt", persist_state="session",
        help="They may have no debt, or use a label this project doesn't read. "
        "This lets them pass the two debt filters.",
    )

# name of the number each active filter needs, who passes, who has no number
checks = []
if min_growth is not None:
    checks.append(("sales growth", df["revenue_growth"] >= min_growth / 100, df["revenue_growth"].isna()))
if min_revenue is not None:
    checks.append(("revenue", df["revenue"] >= min_revenue * 1e6, df["revenue"].isna()))
if margin_up:
    change = df["operating_margin_change"]
    checks.append(("operating margin change", change > 0, change.isna()))
no_debt = df["debt"].isna() & no_debt_ok
if debt_down:
    checks.append(("debt change", (df["debt_change"] < 0) | no_debt, df["debt_change"].isna() & ~no_debt))
if max_ratio is not None:
    checks.append((
        "debt to equity", (df["debt_to_equity"] <= max_ratio) | no_debt,
        df["debt_to_equity"].isna() & ~no_debt,
    ))

in_industry = df["industry"].isin(industries) if industries else df["cik"].notna()
matches = in_industry.copy()
possible = in_industry.copy()
missing = df["name"].map(lambda _: [])
for name, passes, unknown in checks:
    matches &= passes
    possible &= passes | unknown
    missing[unknown] = missing[unknown].map(lambda names, name=name: names + [name])
left_out = possible & ~matches

found = df[matches].sort_values("revenue_growth", ascending=False).reset_index(drop=True)

st.subheader(f"{len(found)} of {len(df)} companies match")
if left_out.any():
    count = left_out.sum()
    st.write(
        f"{count} more {'was' if count == 1 else 'were'} left out because data is missing. "
        "They pass every filter that could be checked."
    )
    with st.expander("Show who was left out"):
        st.dataframe(
            df[left_out].assign(missing=missing.map(", ".join))[["ticker", "name", "missing"]],
            hide_index=True,
            column_config={"ticker": "Ticker", "name": "Company", "missing": "Missing"},
        )
elif checks:
    st.write("No company was left out because of missing data.")

if found.empty:
    st.info("Nothing matches. Try turning a filter off.")
    st.stop()

st.caption("Tick the box at the start of a row to open that company. Click a column name to sort.")
formats = {
    "period_end": day,
    "revenue": money,
    "revenue_growth": growth,
    "operating_margin": percent,
    "operating_margin_change": points,
    "debt": money,
    "debt_change": money_change,
    "debt_to_equity": ratio,
    "free_cash_flow": money,
}
picked = st.dataframe(
    # the styler only changes how numbers look, sorting still uses the real ones
    found[["ticker", "name", *formats, "industry"]].style.format(formats),
    hide_index=True,
    placeholder="n/a",
    on_select="rerun",
    selection_mode="single-row",
    column_config={
        "ticker": "Ticker",
        "name": "Company",
        "period_end": "Year ended",
        "revenue": "Revenue",
        "revenue_growth": "Sales growth",
        "operating_margin": "Operating margin",
        "operating_margin_change": "Margin change",
        "debt": "Debt",
        "debt_change": "Debt change",
        "debt_to_equity": "Debt to equity",
        "free_cash_flow": "Free cash flow",
        "industry": "Industry",
    },
)
st.caption(
    "Each row is the company's latest fiscal year, and changes are against the year before. "
    "\"n/a\" never means zero: the company doesn't report that number, or it can't be worked out, "
    "for example debt to equity when equity is negative."
)

if picked.selection.rows:
    ticker = found["ticker"][picked.selection.rows[0]]
    st.switch_page("company.py", query_params={"ticker": ticker})
