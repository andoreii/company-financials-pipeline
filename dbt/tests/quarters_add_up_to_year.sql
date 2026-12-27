-- only the first reported values, since years and quarters aren't always restated together
with years as (
    select * from {{ ref('fct_financials') }} where period_type = 'year'
)

select y.ticker, y.metric, y.period_end, y.value_first_reported, sum(q.value_first_reported) as quarters
from years y
join {{ ref('fct_financials') }} q
    on q.cik = y.cik and q.metric = y.metric and q.period_type = 'quarter'
    and q.period_start >= y.period_start - 7 and q.period_end <= y.period_end
group by 1, 2, 3, 4
having count(*) = 4
    and bool_or(q.label = 'calculated')
    and abs(sum(q.value_first_reported) - y.value_first_reported) > 1
