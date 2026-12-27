-- how many different periods hide behind one fy and fp
select c.ticker, f.fy, f.fp, count(distinct (f.period_start, f.period_end)) as periods
from raw.raw_company_facts f
join raw.raw_companies c using (cik)
where f.label = 'NetIncomeLoss'
group by 1, 2, 3
order by periods desc
limit 20;
