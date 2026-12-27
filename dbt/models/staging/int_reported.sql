-- one row per company, metric and period, with the first and latest value
with facts as (
    select * from {{ ref('stg_facts') }} where period_type <> 'other'
),

-- whatever the first filing said, under its own best label
first_value as (
    select distinct on (cik, metric, period_type, period_end) *
    from facts
    order by cik, metric, period_type, period_end, filed, priority, accn, period_start
),

-- the latest value sticks to the best label for the period, because later filings
-- sometimes only repeat an old period under a label that means something else
latest_value as (
    select distinct on (cik, metric, period_type, period_end) *
    from facts
    order by cik, metric, period_type, period_end, priority, filed desc, accn desc, period_start
)

select
    f.cik,
    f.metric,
    f.in_final,
    f.period_type,
    l.period_start,
    f.period_end,
    f.value as value_first_reported,
    f.filed as first_filed_date,
    f.accn as first_accn,
    l.value as value_latest,
    l.filed as latest_filed_date,
    l.accn as latest_accn,
    l.label
from first_value f
join latest_value l using (cik, metric, period_type, period_end)
