import csv
import sys

from pipeline.db import SCHEMA, connect
from pipeline.pick_companies import read_list
from pipeline.sec import (
    FACTS_URL,
    SUBMISSIONS_URL,
    get_json,
    get_many,
    latest_report,
    raw_path,
    read_raw,
    save_raw,
)

FACT_COLUMNS = (
    "cik, taxonomy, label, unit, period_start, period_end, value, "
    "accn, fy, fp, form, filed, frame"
)


def wanted_labels():
    with open("dbt/seeds/metric_map.csv") as f:
        return {row["label"] for row in csv.DictReader(f)}


def fact_rows(cik, facts, labels):
    for taxonomy, by_label in facts["facts"].items():
        for label, detail in by_label.items():
            if label not in labels:
                continue
            for unit, items in detail["units"].items():
                for i in items:
                    yield (
                        cik, taxonomy, label, unit, i.get("start"), i["end"], i["val"],
                        i["accn"], i.get("fy"), i.get("fp"), i.get("form"), i["filed"],
                        i.get("frame"),
                    )


def load_company(conn, company, submissions, facts, labels):
    cik = company["cik"]
    accn, filed = latest_report(submissions)
    # exxon got a new id in 2026, so its older numbers sit under the old one
    old = [read_raw("companyfacts", company["old_cik"])] if company["old_cik"] else []
    # swap out everything for the company in one go, so reruns can't add duplicates
    with conn.transaction():
        conn.execute("delete from raw.raw_company_facts where cik = %s", (cik,))
        with conn.cursor().copy(
            f"copy raw.raw_company_facts ({FACT_COLUMNS}) from stdin"
        ) as copy:
            for source in [facts, *old]:
                for row in fact_rows(cik, source, labels):
                    copy.write_row(row)
        conn.execute(
            """
            insert into raw.raw_companies values (%s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (cik) do update set
                ticker = excluded.ticker, name = excluded.name, sic = excluded.sic,
                sic_description = excluded.sic_description,
                fiscal_year_end = excluded.fiscal_year_end,
                latest_accn = excluded.latest_accn, latest_filed = excluded.latest_filed
            """,
            (
                cik, company["ticker"], company["name"], submissions.get("sic"),
                submissions.get("sicDescription"), submissions.get("fiscalYearEnd"),
                accn, filed,
            ),
        )


def update(limit=None):
    """Download and load companies that have filed something new. Returns how many."""
    labels = wanted_labels()
    updated = 0
    with connect() as conn:
        conn.execute(SCHEMA)
        conn.commit()
        loaded = dict(conn.execute("select cik, latest_accn from raw.raw_companies").fetchall())
        conn.commit()
        companies = read_list(limit)
        urls = [SUBMISSIONS_URL.format(c["cik"]) for c in companies]
        for company, submissions in zip(companies, get_many(urls)):
            cik = company["cik"]
            report = latest_report(submissions)
            if report and loaded.get(cik) == report[0]:
                continue
            facts = get_json(FACTS_URL.format(cik))
            old_cik = company["old_cik"]
            if old_cik and not raw_path("companyfacts", old_cik).exists():
                save_raw("companyfacts", old_cik, get_json(FACTS_URL.format(old_cik)))
            save_raw("submissions", cik, submissions)
            save_raw("companyfacts", cik, facts)
            load_company(conn, company, submissions, facts, labels)
            updated += 1
            print(f"loaded {company['ticker']}")
    print(f"{updated} companies updated")
    return updated


def reload():
    """Load again from the saved files, for when metric_map.csv changes."""
    labels = wanted_labels()
    with connect() as conn:
        conn.execute(SCHEMA)
        # start clean, so companies dropped from the list go away too
        conn.execute("truncate raw.raw_companies, raw.raw_company_facts")
        conn.commit()
        for company in read_list():
            cik = company["cik"]
            if raw_path("companyfacts", cik).exists():
                load_company(
                    conn, company, read_raw("submissions", cik),
                    read_raw("companyfacts", cik), labels,
                )


if __name__ == "__main__":
    if sys.argv[1:] == ["reload"]:
        reload()
    else:
        update(int(sys.argv[1]) if len(sys.argv) > 1 else None)
