import gzip
import re

from lxml import html

from pipeline.sec import RAW_DIR, get

ARCHIVE = "https://www.sec.gov/Archives/edgar/data"


def index_url(cik, accn):
    return f"{ARCHIVE}/{cik}/{accn.replace('-', '')}/{accn}-index.htm"


def document_url(cik, accn):
    """Link to the report itself, found through the filing's index page."""
    page = html.fromstring(get(index_url(cik, accn)).content)
    for row in page.xpath("//table[@summary='Document Format Files']//tr[td]"):
        cells = [c.text_content().strip() for c in row.xpath("td")]
        if re.match(r"10-?[KQ]", cells[3]):
            href = row.xpath("td[3]/a/@href")[0]
            return "https://www.sec.gov" + href.replace("/ix?doc=", "")
    return None


def read_document(cik, accn):
    path = RAW_DIR / "filings" / f"{accn}.htm.gz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wb") as f:
            f.write(get(document_url(cik, accn)).content)
    with gzip.open(path) as f:
        return f.read()


def table_rows(document):
    """Every table row in the report as plain text, the way a reader sees it."""
    for row in html.fromstring(document).iter("tr"):
        text = " ".join(" ".join(row.itertext()).split())
        if text:
            yield text
