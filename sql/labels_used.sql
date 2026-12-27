-- which revenue labels each company used, and when
select c.ticker, f.label, min(f.period_end) as first_used, max(f.period_end) as last_used, count(*)
from raw.raw_company_facts f
join raw.raw_companies c using (cik)
where f.label in (
    'RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet'
)
group by 1, 2
order by 1, 3;
