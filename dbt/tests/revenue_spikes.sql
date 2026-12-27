-- a warning for quarters that look like tagging mistakes in the filing itself,
-- l3harris for example gave its 2025 full year the dates of the fourth quarter
{{ config(severity='warn') }}
select *
from (
    select
        ticker, period_end, value_latest,
        lag(value_latest) over company as previous,
        lead(value_latest) over company as next
    from {{ ref('fct_financials') }}
    where period_type = 'quarter' and metric = 'revenue'
    window company as (partition by cik order by period_end)
) quarters
where value_latest > 2.8 * greatest(previous, next) and value_latest > 1e9
