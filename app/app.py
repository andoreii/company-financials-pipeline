from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Company financials", layout="wide")
st.html(Path(__file__).parent / "style.css")

page = st.navigation([
    st.Page("dashboard.py", title="Dashboard", icon=":material/speed:", default=True),
    st.Page("compare.py", title="Compare", icon=":material/stacked_line_chart:"),
])
page.run()
