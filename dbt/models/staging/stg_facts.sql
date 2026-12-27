-- other forms are left out, proxy statements for example repeat net income rounded
select
    f.cik,
    m.metric,
    m.priority,
    m.in_final,
    f.label,
    case
        when f.period_start is null then 'instant'
        when f.period_end - f.period_start between 80 and 100 then 'quarter'
        -- amazon's quarterly reports also give the last 12 months, which isn't a fiscal year
        when f.period_end - f.period_start between 350 and 380 and f.form like '10-K%'
            then 'year'
        else 'other'
    end as period_type,
    f.period_start,
    f.period_end,
    f.value,
    f.accn,
    f.form,
    f.filed
from {{ source('raw', 'raw_company_facts') }} f
join {{ ref('metric_map') }} m using (label)
where f.unit = 'USD'
    and f.value is not null
    and f.form in ('10-K', '10-K/A', '10-KT', '10-KT/A', '10-Q', '10-Q/A')
