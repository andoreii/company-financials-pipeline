from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
companies = pd.read_parquet(ROOT / "data/export/mart_screener.parquet")


def open_app(page=None, **params):
    at = AppTest.from_file(str(ROOT / "app/app.py"), default_timeout=60)
    at.run()
    if page:
        at.switch_page(page)
        for key, value in params.items():
            at.query_params[key] = value
        at.run()
    assert not at.exception
    return at


def set_filters(at, growth=None, margin=False, debt=False, ratio=None, no_debt=False):
    at.number_input(key="growth").set_value(growth)
    at.number_input(key="ratio").set_value(ratio)
    at.checkbox(key="margin").set_value(margin)
    at.checkbox(key="debt").set_value(debt)
    at.checkbox(key="no_debt").set_value(no_debt)
    at.run()
    assert not at.exception


def shown(at):
    # the results are the last table, the first one can be the left out list
    return set(at.dataframe[-1].value["ticker"]) if at.dataframe else set()


@pytest.mark.parametrize("page", [None, "company.py", "compare.py"])
def test_page_runs(page):
    at = open_app(page)
    assert at.title
    assert any("not investment advice" in c.value for c in at.caption)


def test_filters_match_pandas():
    at = open_app()
    set_filters(at)
    assert shown(at) == set(companies["ticker"])

    set_filters(at, growth=10.0, margin=True, debt=True)
    expected = companies.query("revenue_growth >= 0.1 and operating_margin_change > 0 and debt_change < 0")
    assert 0 < len(expected) < len(companies)
    assert shown(at) == set(expected["ticker"])


def test_missing_debt_is_not_zero():
    no_debt = set(companies[companies["debt"].isna()]["ticker"])
    low = set(companies[companies["debt_to_equity"] <= 0.5]["ticker"])
    assert no_debt and low
    at = open_app()

    set_filters(at, ratio=0.5)
    assert shown(at) == low
    assert any("left out because data is missing" in m.value for m in at.markdown)

    set_filters(at, ratio=0.5, no_debt=True)
    assert shown(at) == low | no_debt


def test_company_page_says_not_reported():
    ticker = companies[companies["debt"].isna()]["ticker"].iloc[0]
    at = open_app("company.py", ticker=ticker)
    assert at.selectbox(key="company").value == ticker
    debt = next(m for m in at.metric if m.label == "Debt")
    assert debt.value == "not reported"
    assert not debt.delta
