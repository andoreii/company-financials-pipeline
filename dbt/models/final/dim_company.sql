select
    cik,
    ticker,
    name,
    sic,
    sic_description as industry,
    fiscal_year_end,
    latest_accn,
    latest_filed
from {{ source('raw', 'raw_companies') }}
