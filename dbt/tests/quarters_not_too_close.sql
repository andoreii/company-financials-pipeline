-- only a warning, what's left is mostly companies that changed their fiscal year
{{ config(severity='warn') }}
select *
from (
    select
        ticker, metric, period_end,
        lag(period_end) over (partition by cik, metric order by period_end) as previous_end
    from {{ ref('fct_financials') }}
    where period_type = 'quarter'
) quarters
where period_end - previous_end < 60
