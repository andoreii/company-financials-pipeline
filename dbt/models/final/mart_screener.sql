select distinct on (y.cik)
    c.name,
    c.industry,
    y.*
from {{ ref('mart_yearly') }} y
join {{ ref('dim_company') }} c using (cik)
order by y.cik, y.period_end desc
