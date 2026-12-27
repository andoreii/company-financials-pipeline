-- q4 isn't reported, so work it out from the full year
with reported as (
    select * from {{ ref('int_reported') }} where in_final
),

pieces as (
    select
        y.cik,
        y.metric,
        y.period_end,
        y.value_first_reported as year_first,
        y.value_latest as year_latest,
        y.first_filed_date,
        y.first_accn,
        y.latest_filed_date,
        y.latest_accn,
        count(*) as quarters,
        max(q.period_end) + 1 as period_start,
        sum(q.value_first_reported) as quarters_first,
        sum(q.value_latest) as quarters_latest
    from reported y
    join reported q
        on q.cik = y.cik
        and q.metric = y.metric
        and q.period_type = 'quarter'
        and q.period_start >= y.period_start - 7
        and q.period_end < y.period_end - 60
    where y.period_type = 'year'
        and not exists (
            select 1 from reported r
            where r.cik = y.cik and r.metric = y.metric and r.period_type = 'quarter'
                and r.period_end between y.period_end - 7 and y.period_end + 7
        )
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9
)

select
    cik,
    metric,
    'quarter' as period_type,
    period_start,
    period_end,
    year_first - quarters_first as value_first_reported,
    first_filed_date,
    first_accn,
    -- a restated year minus quarters that were never restated gives nonsense
    case
        when quarters_latest = quarters_first then year_first - quarters_first
        else year_latest - quarters_latest
    end as value_latest,
    case when quarters_latest = quarters_first then first_filed_date else latest_filed_date end
        as latest_filed_date,
    case when quarters_latest = quarters_first then first_accn else latest_accn end as latest_accn
from pieces
where quarters = 3
