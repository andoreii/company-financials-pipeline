import csv
import sys
from pathlib import Path

from pipeline.sec import TICKERS_URL, SUBMISSIONS_URL, get_json, save_raw

LIST_PATH = Path("data/companies.csv")
FIRST_FIVE = ["AAPL", "MSFT", "WMT", "KO", "NVDA"]


def skip_reason(submissions):
    sic = submissions.get("sic") or ""
    forms = set(submissions["filings"]["recent"]["form"])
    if not sic:
        return "no industry code"
    if 6000 <= int(sic) <= 6799:
        return "bank, insurer or real estate"
    if "10-K" not in forms or "10-Q" not in forms:
        return "no 10-K and 10-Q"
    return None


def pick(count):
    # the sec lists companies roughly from biggest to smallest
    listed = list(get_json(TICKERS_URL).values())
    listed.sort(key=lambda c: c["ticker"] not in FIRST_FIVE)

    picked, seen = [], set()
    for company in listed:
        cik = company["cik_str"]
        # some companies have several share classes, keep the first ticker
        if cik in seen:
            continue
        seen.add(cik)
        submissions = get_json(SUBMISSIONS_URL.format(cik))
        reason = skip_reason(submissions)
        if reason:
            print(f"skip {company['ticker']}: {reason}")
            continue
        save_raw("submissions", cik, submissions)
        picked.append({"cik": cik, "ticker": company["ticker"], "name": company["title"]})
        if len(picked) == count:
            break
    return picked


def read_list(limit=None):
    with LIST_PATH.open() as f:
        rows = [{**r, "cik": int(r["cik"])} for r in csv.DictReader(f)]
    return rows[:limit]


if __name__ == "__main__":
    companies = pick(int(sys.argv[1]))
    with LIST_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, ["cik", "ticker", "name"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(companies)
    print(f"saved {len(companies)} companies")
