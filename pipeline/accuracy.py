import csv
from pathlib import Path

from pipeline.db import connect
from pipeline.filing import document_url, index_url

ALL_VALUES = "select * from analytics.fct_financials"

# only the numbers the screener shows
LATEST_YEAR = """
    select f.* from analytics.fct_financials f
    join analytics.mart_screener s using (cik, period_end)
    where f.period_type in ('year', 'instant')
        and f.metric in ('revenue', 'operating_income', 'net_income', 'operating_cash_flow',
                         'capital_spending', 'shareholder_equity', 'debt')
"""


def make_sheet(path, values, count):
    """Pick random values and link the filings, to be filled in by hand."""
    with connect() as conn:
        conn.execute("select setseed(0.77)")
        rows = conn.execute(
            f"""
            select cik, ticker, metric, period_type, period_start, period_end,
                   value_first_reported, label, first_accn
            from (select * from ({values}) v order by cik, metric, period_type, period_end) f
            order by random()
            limit %s
            """,
            (count,),
        ).fetchall()
    with Path(path).open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([
            "ticker", "metric", "period_type", "period_start", "period_end", "our_value",
            "label", "filing", "document", "value_in_filing", "result", "reason",
        ])
        for cik, ticker, metric, kind, start, end, value, label, accn in rows:
            writer.writerow([
                ticker, metric, kind, start, end, value, label,
                index_url(cik, accn), document_url(cik, accn), "", "", "",
            ])


if __name__ == "__main__":
    make_sheet("data/accuracy_check.csv", ALL_VALUES, 100)
    make_sheet("data/accuracy_check_latest.csv", LATEST_YEAR, 50)
