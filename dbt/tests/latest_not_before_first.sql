select *
from {{ ref('fct_financials') }}
where latest_filed_date < first_filed_date
