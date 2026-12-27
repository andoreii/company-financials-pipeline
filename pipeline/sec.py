import gzip
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import batched
from pathlib import Path

import requests
from dotenv import load_dotenv

RAW_DIR = Path("data/raw")
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{:010d}.json"

# the limit is 10 requests a second, this keeps us at 4
MIN_GAP = 0.25
_last_request = 0.0
_session = None
_lock = threading.Lock()


def _get_session():
    global _session
    if _session is None:
        load_dotenv()
        agent = os.getenv("SEC_USER_AGENT", "").strip()
        if "@" not in agent:
            raise SystemExit("Set SEC_USER_AGENT in .env to a name and contact email.")
        _session = requests.Session()
        _session.headers["User-Agent"] = agent
    return _session


def get(url, tries=5):
    global _last_request
    session = _get_session()
    for attempt in range(tries):
        with _lock:
            time.sleep(max(0, _last_request + MIN_GAP - time.monotonic()))
            _last_request = time.monotonic()
        try:
            response = session.get(url, timeout=60)
        except (requests.ConnectionError, requests.Timeout):
            response = None
        if response is not None:
            if response.status_code == 200:
                return response
            # 403 is what the sec sends when you go too fast
            if response.status_code not in (403, 429, 500, 502, 503, 504):
                response.raise_for_status()
        if attempt < tries - 1:
            time.sleep(5 * 2**attempt)
    raise RuntimeError(f"gave up on {url}")


def get_json(url):
    return get(url).json()


def get_many(urls):
    """Fetch several at once, in order. The lock in get() keeps the overall speed down."""
    with ThreadPoolExecutor(4) as pool:
        # small batches, so finished downloads don't pile up in memory
        for batch in batched(urls, 20):
            yield from pool.map(get_json, batch)


def raw_path(kind, cik):
    return RAW_DIR / kind / f"CIK{cik:010d}.json.gz"


def save_raw(kind, cik, data):
    path = raw_path(kind, cik)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump(data, f)
    tmp.replace(path)


def read_raw(kind, cik):
    with gzip.open(raw_path(kind, cik), "rt") as f:
        return json.load(f)


def latest_report(submissions):
    """Newest 10-K or 10-Q as (accession number, filed date), or None."""
    recent = submissions["filings"]["recent"]
    reports = [
        (filed, accn)
        for form, accn, filed in zip(
            recent["form"], recent["accessionNumber"], recent["filingDate"]
        )
        if form in ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT")
    ]
    if not reports:
        return None
    filed, accn = max(reports)
    return accn, filed
