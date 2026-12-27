-- yearly revenue, straight from the raw table
-- goes by the dates, since fy is the year of the filing and not of the number
select distinct on (c.ticker, f.period_end)
    c.ticker,
    f.period_end,
    f.label,
    f.value / 1e9 as revenue_billions,
    f.filed
from raw.raw_company_facts f
join raw.raw_companies c using (cik)
where f.label in (
        'RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet'
    )
    and f.unit = 'USD'
    and f.period_end - f.period_start between 350 and 380
order by
    c.ticker,
    f.period_end desc,
    -- walmart's contract revenue leaves out membership fees, so total revenues goes first
    f.label = 'Revenues' desc,
    f.filed desc;
