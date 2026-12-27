from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
companies = pd.read_parquet(ROOT / "data/export/mart_screener.parquet")


def open_app(**params):
    at = AppTest.from_file(str(ROOT / "app/app.py"), default_timeout=60)
    for key, value in params.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception
    return at


def html(at):
    return " ".join(h.proto.body for h in at.get("html"))


def set_filters(at, growth=None, margin=False, debt=False, ratio=None, no_debt=False):
    at.number_input(key="growth").set_value(growth)
    at.number_input(key="ratio").set_value(ratio)
    at.checkbox(key="margin").set_value(margin)
    at.checkbox(key="debt").set_value(debt)
    at.checkbox(key="no_debt").set_value(no_debt)
    at.run()
    assert not at.exception


def shown(at):
    # the first table can be the left out list
    return set(at.dataframe[-1].value["ticker"]) if at.dataframe else set()


@pytest.mark.parametrize("ticker", ["AAPL", "XOM", "LHX", "SKYD", "TEM"])
def test_company_opens(ticker):
    at = open_app(ticker=ticker)
    assert at.selectbox(key="company").value == ticker


def test_every_measure_works():
    at = open_app(ticker="XOM")
    for measure in at.selectbox(key="measure").options:
        at.selectbox(key="measure").select(measure).run()
        assert not at.exception, measure
    at.selectbox(key="measure").select("Revenue").run()
    at.segmented_control(key="view").set_value("Quarterly").run()
    at.segmented_control(key="span").set_value("All").run()
    assert not at.exception


def test_compare_page():
    at = open_app(ticker="MU")
    at.switch_page("compare.py").run()
    assert not at.exception
    assert at.multiselect(key="picks").value == ["MU", "MSFT", "GOOGL"]
    assert "Debt to equity" in html(at)
    at.multiselect(key="picks").set_value(["LHX", "TEM"]).run()
    assert not at.exception
    at.multiselect(key="picks").set_value([]).run()
    assert not at.exception

    # the dashboard keeps its company
    at.switch_page("dashboard.py").run()
    assert at.selectbox(key="company").value == "MU"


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
    assert set(at.dataframe[0].value["ticker"]) == set(companies[companies["debt_to_equity"].isna()]["ticker"])

    set_filters(at, ratio=0.5, no_debt=True)
    assert shown(at) == low | no_debt


def test_missing_debt_says_not_reported():
    ticker = companies[companies["debt"].isna()]["ticker"].iloc[0]
    card = html(open_app(ticker=ticker)).split(">Debt</div>")[1].split("</div>")[0]
    assert "not reported" in card
