select cik, metric, period_type, period_end, count(*)
from {{ ref('fct_financials') }}
group by 1, 2, 3, 4
having count(*) > 1
