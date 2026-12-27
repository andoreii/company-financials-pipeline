from pipeline.load import fact_rows
from pipeline.pick_companies import skip_reason
from pipeline.sec import latest_report


def submissions(sic="3571", forms=("10-Q", "10-K")):
    n = len(forms)
    return {
        "sic": sic,
        "filings": {
            "recent": {
                "form": list(forms),
                "accessionNumber": [f"a{i}" for i in range(n)],
                "filingDate": [f"2025-0{i + 1}-01" for i in range(n)],
            }
        },
    }


def test_latest_report_ignores_other_forms():
    assert latest_report(submissions(forms=("10-K", "10-Q", "8-K"))) == ("a1", "2025-02-01")
    assert latest_report(submissions(forms=("8-K",))) is None


def test_skip_reason():
    assert skip_reason(submissions()) is None
    assert skip_reason(submissions(sic="6021")) == "bank, insurer or real estate"
    assert skip_reason(submissions(sic="6798")) == "bank, insurer or real estate"
    assert skip_reason(submissions(forms=("20-F",))) == "no 10-K and 10-Q"
    assert skip_reason(submissions(sic="")) == "no industry code"


def test_balance_sheet_facts_have_no_start():
    item = {"end": "2024-12-31", "val": 5, "accn": "x", "filed": "2025-02-01"}
    facts = {"facts": {"us-gaap": {
        "Assets": {"units": {"USD": [item]}},
        "Other": {"units": {"USD": [item]}},
    }}}
    rows = list(fact_rows(1, facts, {"Assets"}))
    assert len(rows) == 1
    assert rows[0][4] is None
