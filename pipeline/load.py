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


def ids(company):
    return [cik for cik in (company["cik"], company["old_cik"]) if cik]


def newest(submissions):
    """Latest report across a company's ids, as (filed date, accession number)."""
    reports = [latest_report(s) for s in submissions]
    return max((filed, accn) for accn, filed in filter(None, reports))


def read_saved(company):
    submissions = [read_raw("submissions", cik) for cik in ids(company)]
    facts = [
        read_raw("companyfacts", cik)
        for cik in ids(company)
        if raw_path("companyfacts", cik).exists()
    ]
    return submissions, facts


def load_company(conn, company, submissions, facts, labels):
    cik = company["cik"]
    filed, accn = newest(submissions)
    details = submissions[0]
    # swap out everything for the company in one go, so reruns can't add duplicates
    with conn.transaction():
        conn.execute("delete from raw.raw_company_facts where cik = %s", (cik,))
        with conn.cursor().copy(
            f"copy raw.raw_company_facts ({FACT_COLUMNS}) from stdin"
        ) as copy:
            for source in facts:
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
                cik, company["ticker"], company["name"], details.get("sic"),
                details.get("sicDescription"), details.get("fiscalYearEnd"),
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
        fetched = get_many([SUBMISSIONS_URL.format(cik) for c in companies for cik in ids(c)])
        for company in companies:
            submissions = {cik: next(fetched) for cik in ids(company)}
            if loaded.get(company["cik"]) == newest(submissions.values())[1]:
                continue
            for cik, s in submissions.items():
                save_raw("submissions", cik, s)
                # a brand new id has no numbers yet
                if latest_report(s):
                    save_raw("companyfacts", cik, get_json(FACTS_URL.format(cik)))
            load_company(conn, company, *read_saved(company), labels)
            updated += 1
            print(f"loaded {company['ticker']}", flush=True)
        # companies that were taken off the list
        listed = [c["cik"] for c in read_list()]
        for table in ("raw_companies", "raw_company_facts"):
            conn.execute(f"delete from raw.{table} where cik <> all(%s)", (listed,))
    print(f"{updated} companies updated")
    return updated


def reload():
    """Load again from the saved files, for when metric_map.csv changes."""
    labels = wanted_labels()
    with connect() as conn:
        conn.execute(SCHEMA)
        conn.commit()
        for company in read_list():
            if raw_path("submissions", company["cik"]).exists():
                load_company(conn, company, *read_saved(company), labels)


if __name__ == "__main__":
    if sys.argv[1:] == ["reload"]:
        reload()
    else:
        update(int(sys.argv[1]) if len(sys.argv) > 1 else None)
