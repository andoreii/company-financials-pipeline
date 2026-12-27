import streamlit as st

st.set_page_config(page_title="Company financials", layout="wide")

page = st.navigation([
    st.Page("screener.py", title="Screener", default=True),
    st.Page("company.py", title="Company"),
    st.Page("compare.py", title="Compare"),
], position="top")
page.run()

st.divider()
st.caption(
    "A personal learning project, not investment advice. "
    "The numbers come from company filings on [SEC EDGAR](https://www.sec.gov/edgar) and may contain mistakes."
)
