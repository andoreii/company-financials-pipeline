select *
from (
    select
        ticker, metric, period_end,
        lag(period_end) over (partition by cik, metric order by period_end) as previous_end
    from {{ ref('fct_financials') }}
    where period_type = 'year'
) years
where period_end - previous_end < 340
