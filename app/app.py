import re
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from common import (
    COLORS, card, chip, day, growth, line_chart, load, money, money_change, percent, points, ratio,
)

st.set_page_config(page_title="Company financials", layout="wide")
st.html(Path(__file__).parent / "style.css")

# name, how to show it, and the reported number it's mostly made of
MEASURES = {
    "revenue": ("Revenue", money, "revenue"),
    "revenue_growth": ("Sales growth", growth, "revenue"),
    "gross_profit": ("Gross profit", money, "gross_profit"),
    "gross_margin": ("Gross margin", percent, "gross_profit"),
    "operating_income": ("Operating income", money, "operating_income"),
    "operating_margin": ("Operating margin", percent, "operating_income"),
    "net_income": ("Net income", money, "net_income"),
    "net_margin": ("Net margin", percent, "net_income"),
    "operating_cash_flow": ("Operating cash flow", money, "operating_cash_flow"),
    "capital_spending": ("Capital spending", money, "capital_spending"),
    "free_cash_flow": ("Free cash flow", money, "operating_cash_flow"),
    "debt": ("Debt", money, "debt"),
    "debt_to_equity": ("Debt to equity", ratio, "debt"),
    "cash": ("Cash", money, "cash"),
    "shareholder_equity": ("Shareholder equity", money, "shareholder_equity"),
    "total_assets": ("Total assets", money, "total_assets"),
    "total_liabilities": ("Total liabilities", money, "total_liabilities"),
}
TABLE = [
    ("period_end", "Year ended", day),
    ("revenue", "Revenue", money),
    ("revenue_growth", "Sales growth", growth),
    ("gross_margin", "Gross margin", percent),
    ("operating_margin", "Operating margin", percent),
    ("operating_margin_change", "Margin change", points),
    ("net_margin", "Net margin", percent),
    ("net_income", "Net income", money),
    ("free_cash_flow", "Free cash flow", money),
    ("debt", "Debt", money),
    ("debt_change", "Debt change", money_change),
    ("debt_to_equity", "Debt to equity", ratio),
]

df = load("mart_screener").sort_values("name", key=lambda s: s.str.lower()).reset_index(drop=True)
companies = df.set_index("ticker")
all_years = load("mart_yearly").sort_values("period_end")


def label(ticker):
    return f"{companies['name'][ticker]} ({ticker})"


def picked_company():
    st.query_params["ticker"] = st.session_state.company


def picked_row(tickers):
    cells = st.session_state.matches.selection.cells
    if cells:
        st.session_state.company = tickers[cells[0][0]]
        picked_company()


# sidebar: which company, and the filters

if "company" not in st.session_state:
    asked = st.query_params.get("ticker", "").upper()
    st.session_state.company = asked if asked in companies.index else "AAPL"

with st.sidebar:
    st.html('<div class="brand"><i></i>Company financials</div>')
    ticker = st.selectbox(
        "Company", companies.index, key="company", on_change=picked_company,
        filter_mode="contains", format_func=label,
    )
    st.html('<div class="group">Screener</div>')
    st.session_state.setdefault("growth", 0.0)
    min_growth = st.number_input(
        "Sales growth of at least (%)", value=None, step=5.0, format="%.1f", placeholder="any",
        key="growth", help="Leave empty to turn this filter off.",
    )
    margin_up = st.checkbox("Operating margin improved", value=True, key="margin")
    debt_down = st.checkbox("Debt went down", value=True, key="debt")
    st.html('<div class="group">More filters</div>')
    industries = st.multiselect(
        "Industry", sorted(df["industry"].unique()), placeholder="all", select_all=False,
        filter_mode="contains", key="industry",
    )
    min_revenue = st.number_input(
        "Yearly revenue of at least ($M)", min_value=0.0, value=None, step=1000.0, format="%.0f",
        placeholder="any", key="revenue", help="Yearly revenue in millions of dollars.",
    )
    max_ratio = st.number_input(
        "Debt to equity of at most", min_value=0.0, value=None, step=0.5, format="%.2f", placeholder="any",
        key="ratio", help="There is no ratio when equity is zero or negative.",
    )
    no_debt_ok = st.checkbox(
        "Include unknown debt", key="no_debt",
        help="These companies may have no debt, or use a label this project doesn't read. "
        "This lets them pass the two debt filters.",
    )
    st.caption(
        "A learning project, not investment advice. Numbers come from "
        "[SEC filings](https://www.sec.gov/edgar) and may contain mistakes."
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
found = df[matches].sort_values("revenue", ascending=False).reset_index(drop=True)

# the chosen company

latest = companies.loc[ticker]
years = all_years[all_years["ticker"] == ticker]
facts = load("fct_financials", latest["cik"]).sort_values("period_end")

with st.container(key="head", horizontal=True, vertical_alignment="center", wrap=False):
    st.html(
        f'<div class="title"><h1>{escape(latest["name"])}</h1>{chip(ticker)}'
        f'<span class="muted">{escape(latest["industry"])} · year ended {day(latest["period_end"])}</span></div>'
    )
    span = st.segmented_control(
        "Years to show", ["5Y", "10Y", "All"], default="10Y", required=True, key="span",
        label_visibility="collapsed", width="content",
    )
since = pd.Timestamp.min if span == "All" else latest["period_end"] - pd.DateOffset(years=int(span[:-1]), days=-20)


def history(measure):
    rows = years[years["period_end"] >= since]
    return pd.DataFrame({"date": rows["period_end"], "value": rows[measure]})


before = years[years["period_end"] == latest["previous_period_end"]]
cash_change = latest["free_cash_flow"] - before["free_cash_flow"].iloc[0] if len(before) else None
margin = latest["operating_margin"]


def up(x):
    return None if pd.isna(x) or x == 0 else x > 0


def down(x):
    return None if pd.isna(x) or x == 0 else x < 0


with st.container(key="cards"):
    cols = st.columns(4, wrap=False)
    with cols[0]:
        card("Revenue", money(latest["revenue"]), growth(latest["revenue_growth"]),
             up(latest["revenue_growth"]), history("revenue"), money, "#1f9a7c")
    with cols[1]:
        card("Operating margin", "not reported" if pd.isna(margin) else percent(margin),
             points(latest["operating_margin_change"]), up(latest["operating_margin_change"]),
             history("operating_margin"), percent, "#9a9a3c", help="Operating income divided by revenue.")
    with cols[2]:
        card("Free cash flow", money(latest["free_cash_flow"]), money_change(cash_change), up(cash_change),
             history("free_cash_flow"), money, "#4a6fd4", bars=True,
             help="Operating cash flow minus capital spending.")
    with cols[3]:
        card("Debt", money(latest["debt"]), money_change(latest["debt_change"]), down(latest["debt_change"]),
             history("debt"), money, "#d4574e", bars=True)

with st.container(key="body"):
    left, right = st.columns([1.35, 1], wrap=False, gap="medium")

with left:
    with st.container(key="trend", height="stretch"):
        with st.container(key="trend_head", horizontal=True, vertical_alignment="center", wrap=False):
            measure = st.selectbox(
                "Measure", list(MEASURES), format_func=lambda m: MEASURES[m][0], key="measure",
                label_visibility="collapsed",
            )
            name, show, source = MEASURES[measure]
            quarters = facts[(facts["period_type"] == "quarter") & (facts["metric"] == measure)]
            view = "Yearly"
            if len(quarters):
                view = st.segmented_control(
                    "Period", ["Yearly", "Quarterly"], default="Yearly", required=True, key="view",
                    label_visibility="collapsed", width="content",
                )
        if view == "Yearly":
            line_chart(history(measure).assign(series=ticker), show, area=True)
        else:
            rows = quarters[quarters["period_end"] >= since]
            rows = pd.DataFrame({"date": rows["period_end"], "series": ticker, "value": rows["value_latest"]})
            line_chart(rows, show, max_gap=130, area=True)

    with st.container(key="found", height="stretch"):
        with st.container(key="found_head", horizontal=True, vertical_alignment="center", wrap=False):
            st.html(
                f'<div class="title"><h2>Matching companies</h2>'
                f'{chip(f"{len(found)} of {len(df)}")}</div>'
            )
            if left_out.any():
                with st.popover(f"{left_out.sum()} left out", type="tertiary", width="content"):
                    st.caption("They pass every filter that could be checked, but these numbers are missing.")
                    st.dataframe(
                        df[left_out].assign(missing=missing.map(", ".join))[["ticker", "name", "missing"]],
                        hide_index=True, key="left_out", height=260,
                        column_config={"ticker": "Ticker", "name": "Company", "missing": "Missing"},
                    )
        if found.empty:
            st.html('<div class="empty">Nothing matches. Try turning a filter off.</div>')
        else:
            sales = all_years[all_years["period_end"] >= since].groupby("ticker")["revenue"].apply(
                lambda s: s.dropna().tolist()
            )
            formats = {
                "revenue": money, "revenue_growth": growth, "operating_margin_change": points,
                "debt_change": money_change, "operating_margin": percent, "debt": money,
                "debt_to_equity": ratio, "free_cash_flow": money, "period_end": day,
            }
            table = found.assign(sales=found["ticker"].map(sales))
            table = table[["ticker", "name", "sales", *formats, "industry"]]
            # the styler only changes how numbers look, sorting still uses the real ones
            table = table.style.format(formats)
            table = table.map(lambda x: f"color: {'#1a7f64' if x > 0 else '#c2453c'}" if x else "",
                              subset=["revenue_growth", "operating_margin_change"])
            table = table.map(lambda x: f"color: {'#1a7f64' if x < 0 else '#c2453c'}" if x else "",
                              subset=["debt_change"])
            st.dataframe(
                table, key="matches", hide_index=True, height="stretch", row_height=34, placeholder="n/a",
                on_select=lambda: picked_row(found["ticker"].tolist()), selection_mode="single-cell",
                column_config={
                    "ticker": st.column_config.Column("Ticker", width=62, pinned=True),
                    "name": st.column_config.Column("Company", width=140),
                    "sales": st.column_config.LineChartColumn("Sales trend", width=90, color="#1f9a7c"),
                    "revenue": st.column_config.Column("Revenue", width=74),
                    "revenue_growth": st.column_config.Column("Growth", width=68),
                    "operating_margin_change": st.column_config.Column("Margin change", width=100, help="Change in operating margin."),
                    "debt_change": st.column_config.Column("Debt change", width=88),
                    "operating_margin": "Operating margin",
                    "debt": "Total debt",
                    "debt_to_equity": "Debt to equity",
                    "free_cash_flow": "Free cash flow",
                    "period_end": "Year ended",
                    "industry": "Industry",
                },
            )

with right:
    with st.container(key="compare", height="stretch"):
        with st.container(key="compare_head", horizontal=True, vertical_alignment="center", wrap=False):
            st.html(f'<div class="title"><h2>Compare</h2><span class="muted">{name}</span></div>')
            as_table = st.segmented_control(
                "Compare as", ["Chart", "Table"], default="Chart", required=True, key="compare_as",
                label_visibility="collapsed", width="content",
            ) == "Table"
        others = st.multiselect(
            "Compare with", companies.index, default=["MSFT", "GOOGL"], max_selections=3, select_all=False,
            filter_mode="contains", key="others", format_func=str, label_visibility="collapsed",
            placeholder="Add companies to compare",
        )
        picks = [ticker] + [t for t in others if t != ticker]
        if as_table:
            head = "".join(f'<th><i style="background:{c}"></i>{t}</th>' for t, c in zip(picks, COLORS))
            body = "".join(
                f"<tr><td>{title}</td>" + "".join(f"<td>{escape(f(companies[col][t]))}</td>" for t in picks) + "</tr>"
                for col, title, f in TABLE
            )
            st.html(f'<div class="scroll"><table><tr><th></th>{head}</tr>{body}</table></div>')
        else:
            rows = pd.concat([all_years[all_years["ticker"] == t] for t in picks])
            rows = rows[rows["period_end"] >= since]
            line_chart(
                pd.DataFrame({"date": rows["period_end"], "series": rows["ticker"], "value": rows[measure]}), show
            )

    with st.container(key="filings", height="stretch"):
        st.html(
            f'<div class="title"><h2>Filings</h2><span class="muted">{MEASURES[source][0]}, '
            f'{view.lower()}</span></div>'
        )
        rows = facts[facts["metric"] == source]
        if (rows["period_type"] == "instant").all():
            # balance sheet numbers are for one day, so yearly means the last day of the fiscal year
            rows = rows[rows["period_end"].isin(years["period_end"])]
        else:
            rows = rows[rows["period_type"] == ("year" if view == "Yearly" else "quarter")]

        def link(value, accn):
            folder = accn.replace("-", "")
            url = f"https://www.sec.gov/Archives/edgar/data/{latest['cik']}/{folder}/{accn}-index.htm"
            return f'<a href="{url}" target="_blank" rel="noopener">{money(value)}</a>'

        items = ""
        for r in rows.sort_values("period_end", ascending=False).itertuples():
            # RevenueFromContract -> Revenue from contract
            how = re.sub(r"(?<!^)([A-Z])", lambda m: " " + m[1].lower(), r.label).capitalize()
            was = ""
            if r.value_latest != r.value_first_reported:
                was = f'<span class="chip">first {link(r.value_first_reported, r.first_accn)}</span>'
            items += (
                f'<div class="row"><div><b>{day(r.period_end)}</b><small title="{escape(r.label)}">{escape(how)}</small></div>'
                f'{was}<div class="num">{link(r.value_latest, r.latest_accn)}</div></div>'
            )
        st.html(f'<div class="scroll">{items}</div>' if items else '<div class="empty">Not reported</div>')
