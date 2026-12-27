# Company financials pipeline

I wanted to answer one question with real data: which US companies are growing sales, improving profit margins and reducing debt?

US public companies have to file their financial reports with the SEC, and the SEC publishes the numbers for free. This project downloads them for 500 large companies, cleans them up so they can be compared, and shows them in a small dashboard.

You can try it here: [company-financials-pipeline.streamlit.app](https://company-financials-pipeline.streamlit.app). If nobody has opened it for a while, it takes a moment to wake up.

![The dashboard, with one company open and the matching companies below it](screenshot.png)

I built it to learn how a data pipeline works from start to finish. It's a personal learning project and not investment advice.

## What I found

These numbers are from December 27, 2026, comparing each company's latest full year with the year before.

- 85 companies did all three. That's out of 380 where I had all the numbers. The biggest are Apple, Microsoft, Micron, Broadcom and RTX.
- Growing is the easy part. 429 of 496 companies grew their sales, but only 252 of 434 improved their operating margin, and only 165 of 437 cut their debt.
- Nine companies did all three for three years in a row: Apple, Allegion, Carnival, TechnipFMC, Howmet, Okta, ResMed, Trane and Vertiv.
- None of the 27 electric utilities cut their debt.
- About 13% of the yearly sales, profit and cash flow numbers were changed in a later filing. I keep both the first number and the latest one.

## How it works

```mermaid
flowchart LR
    sec([SEC filings]) --> python
    subgraph dagster [Dagster runs it weekly]
        python["<b>Python</b><br>download"] --> postgres[("<b>PostgreSQL</b><br>store<br>(in Docker)")]
        postgres --> dbt["<b>dbt + SQL</b><br>clean and test"]
        dbt --> parquet["<b>pandas</b><br>save as Parquet"]
    end
    parquet --> app(["<b>Streamlit + Altair</b><br>dashboard"])
```

## Running it

You need [uv](https://docs.astral.sh/uv/) and Docker. To run just the app with the data that's already here:

```bash
uv run streamlit run app/app.py
```

To run the whole pipeline, copy `.env.example` to `.env` and fill it in. The SEC wants a name and email in `SEC_USER_AGENT`, and `DATABASE_URL` for the included database is `postgresql://financials:financials@localhost:5433/financials`. Then:

```bash
docker compose up -d
uv run python -m pipeline.load
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run python -m pipeline.export
```

The first download takes a few minutes and about 750 MB of disk with the database. `uv run dagster dev -m pipeline.schedule` opens Dagster, where you can turn on the weekly schedule, and `uv run pytest` runs the Python tests.

## Where the data comes from

Everything comes from the [SEC's EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). The 500 companies are in `data/companies.csv`. They're the largest ones on the SEC's own list, without banks, insurers, real estate funds and companies that file as foreign.
