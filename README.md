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

1. Python downloads the filings data from the SEC and loads it into PostgreSQL. After the first time, it only updates companies with new filings.
2. dbt turns it into clean tables. Companies use different labels for the same thing, so a list in `dbt/seeds/metric_map.csv` says which labels count as revenue, debt and so on.
3. The clean tables are saved as Parquet files in `data/export`, and the Streamlit app reads those.
4. Dagster can run all of it once a week.

A few things were harder than I expected:

- **Fiscal years.** The year and quarter fields in the SEC data describe the filing and not the number, so I work out the period from the dates.
- **Fourth quarters.** Companies don't report them separately, so I subtract the first three quarters from the full year.
- **Debt.** There's no single label for it. I add long-term debt, the part of it due within a year, and short-term borrowing, and try not to count anything twice. Leases are only in there when a company mixes them into its debt label.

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

The first download takes a few minutes and about 750 MB of disk with the database. `uv run dagster dev -m pipeline.schedule` starts the weekly schedule, and `uv run pytest` runs the Python tests.

## Where the data comes from

Everything comes from the [SEC's EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). The 500 companies are in `data/companies.csv`. They're the largest ones on the SEC's own list, without banks, insurers, real estate funds and companies that file as foreign.

## How far to trust it

I compared 100 random numbers with the original filings and 97 matched. I also checked 50 from the latest year, which is what the screener shows, and all 50 matched. Debt got its own check of 30 random totals, and 26 matched. The lists are in `data/`.

- Debt is the weakest number. Some companies use their own labels for part of it, so it can be too low. The change from one year to the next can be off too.
- Some numbers are missing. JNJ, GE and IBM don't label operating income, for example, so they can't pass the margin filter. The app shows who was left out and why.
- Mistakes in the filings end up here too. L3Harris has no revenue for its latest year because of one.
- The SEC's data can be behind or incomplete. Clorox's 2026 annual report isn't in it yet.
- "First reported" means first in the SEC's data, which starts around 2009. For older years it can be a number that had already been changed.
- Companies end their fiscal years in different months, so "latest year" isn't the same 12 months for everyone.
