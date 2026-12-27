with everything as (
    select
        cik, metric, period_type, period_start, period_end,
        value_first_reported, first_filed_date, value_latest, latest_filed_date,
        first_accn, latest_accn, label
    from {{ ref('int_reported') }}
    where in_final

    union all

    select
        cik, metric, period_type, period_start, period_end,
        value_first_reported, first_filed_date, value_latest, latest_filed_date,
        first_accn, latest_accn, 'calculated'
    from {{ ref('int_fourth_quarters') }}

    union all

    select
        cik, 'debt', 'instant', null, period_end,
        value_first, first_filed_date, value_latest, latest_filed_date,
        first_accn, latest_accn, 'calculated'
    from {{ ref('int_debt') }}
)

select
    e.cik,
    c.ticker,
    e.metric,
    e.period_type,
    e.period_start,
    e.period_end,
    e.value_first_reported,
    e.first_filed_date,
    e.value_latest,
    e.latest_filed_date,
    e.first_accn,
    e.latest_accn,
    e.label
from everything e
join {{ ref('dim_company') }} c using (cik)
