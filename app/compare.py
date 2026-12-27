from html import escape

import pandas as pd
import streamlit as st

from common import COLORS, MEASURES, TABLE, first_day, line_chart, load, years_to_show

companies = load("mart_screener").sort_values("name", key=lambda s: s.str.lower()).set_index("ticker")
years = load("mart_yearly").sort_values("period_end")

if "picks" not in st.session_state:
    # start with the company that was open on the dashboard
    start = [st.session_state.get("company", "AAPL"), "MSFT", "GOOGL"]
    st.session_state.picks = list(dict.fromkeys(start))

with st.sidebar:
    st.html('<div class="group">Companies</div>')
    picks = st.multiselect(
        "Pick up to 4", companies.index, max_selections=4, select_all=False, filter_mode="contains",
        key="picks", persist_state="session", format_func=lambda t: f"{companies['name'][t]} ({t})",
        placeholder="Add a company",
    )

with st.container(key="head", horizontal=True, vertical_alignment="center", wrap=False):
    names = "".join(f'<span class="who"><i style="background:{c}"></i>{t}</span>' for t, c in zip(picks, COLORS))
    st.html(f'<div class="title"><h1>Compare</h1>{names}</div>')
    span = years_to_show()

if not picks:
    st.html('<div class="empty">Pick a company on the left.</div>')
    st.stop()

rows = years[years["ticker"].isin(picks)]
rows = rows[rows["period_end"] >= first_day(span, rows["period_end"].max())]

with st.container(key="body"):
    left, right = st.columns([1.35, 1], wrap=False, gap="medium")

with left:
    defaults = ["revenue", "operating_margin", "free_cash_flow", "debt"]
    for row in range(2):
        with st.container(key=f"charts{row}", height="stretch"):
            for i, col in zip([row * 2, row * 2 + 1], st.columns(2, wrap=False)):
                with col:
                    measure = st.selectbox(
                        f"Measure {i + 1}", list(MEASURES), index=list(MEASURES).index(defaults[i]),
                        format_func=lambda m: MEASURES[m][0], key=f"measure{i}", persist_state="session",
                        label_visibility="collapsed",
                    )
                    line_chart(
                        pd.DataFrame({"date": rows["period_end"], "series": rows["ticker"], "value": rows[measure]}),
                        MEASURES[measure][1], names=picks,
                    )

with right:
    with st.container(key="numbers", height="stretch"):
        st.html('<div class="title"><h2>Latest year</h2></div>')
        head = "".join(f'<th><i style="background:{c}"></i>{t}</th>' for t, c in zip(picks, COLORS))
        body = "".join(
            f"<tr><td>{title}</td>" + "".join(f"<td>{escape(show(companies[col][t]))}</td>" for t in picks) + "</tr>"
            for col, title, show in TABLE
        )
        st.html(f'<div class="scroll"><table><tr><th></th>{head}</tr>{body}</table></div>')
