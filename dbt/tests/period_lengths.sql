-- calculated fourth quarters can run longer, some companies use 16 or 17 weeks
select *
from {{ ref('fct_financials') }}
where (period_type = 'year' and period_end - period_start not between 350 and 380)
    or (period_type = 'quarter' and label <> 'calculated'
        and period_end - period_start not between 80 and 100)
    or (period_type = 'quarter' and label = 'calculated'
        and period_end - period_start not between 75 and 125)
    or (period_type = 'instant' and period_start is not null)
    or (period_type <> 'instant' and period_start is null)
