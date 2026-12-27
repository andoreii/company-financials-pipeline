import csv
import sys
from itertools import batched
from pathlib import Path

from pipeline.sec import TICKERS_URL, SUBMISSIONS_URL, get_json, get_many, save_raw

LIST_PATH = Path("data/companies.csv")
FIRST_FIVE = ["AAPL", "MSFT", "WMT", "KO", "NVDA"]

# exxon and sysco moved to a new id in 2026 and haven't filed a 10-K under it yet
OLD_CIKS = {2115436: 34088, 2134688: 96021}

# enbridge, canadian pacific and imperial oil file 10-Ks but report in canadian dollars
OTHER_CURRENCY = {895728, 16875, 49938}


def skip_reason(submissions, moved=False):
    sic = submissions.get("sic") or ""
    forms = set(submissions["filings"]["recent"]["form"])
    if not sic:
        return "no industry code"
    if 6000 <= int(sic) <= 6799:
        return "bank, insurer or real estate"
    if not moved and not {"10-K", "10-Q"} <= forms:
        return "no 10-K and 10-Q"
    return None


def pick(count):
    # the sec lists companies roughly from biggest to smallest
    listed = list(get_json(TICKERS_URL).values())
    listed.sort(key=lambda c: c["ticker"] not in FIRST_FIVE)

    # some companies have several share classes, keep the first ticker
    unique = {}
    for company in listed:
        unique.setdefault(company["cik_str"], company)

    picked = []
    for batch in batched(unique.values(), 40):
        urls = [SUBMISSIONS_URL.format(c["cik_str"]) for c in batch]
        for company, submissions in zip(batch, get_many(urls)):
            add_company(picked, company, submissions)
        if len(picked) >= count:
            break
    return picked[:count]


def add_company(picked, company, submissions):
    cik = company["cik_str"]
    reason = skip_reason(submissions, moved=cik in OLD_CIKS)
    if cik in OTHER_CURRENCY:
        reason = "not in us dollars"
    if reason:
        print(f"skip {company['ticker']}: {reason}")
        return
    save_raw("submissions", cik, submissions)
    picked.append({
        "cik": cik,
        "ticker": company["ticker"],
        "name": company["title"],
        "old_cik": OLD_CIKS.get(cik, ""),
    })


def read_list(limit=None):
    with LIST_PATH.open() as f:
        rows = [
            {**r, "cik": int(r["cik"]), "old_cik": int(r["old_cik"] or 0)}
            for r in csv.DictReader(f)
        ]
    return rows[:limit]


if __name__ == "__main__":
    companies = pick(int(sys.argv[1]))
    with LIST_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, ["cik", "ticker", "name", "old_cik"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(companies)
    print(f"saved {len(companies)} companies")
