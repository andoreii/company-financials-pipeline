-- other forms are left out, proxy statements for example repeat net income rounded
with facts as (
    select
        f.cik,
        m.metric,
        m.priority,
        m.in_final,
        f.label,
        case
            when m.is_balance and f.period_start is null then 'instant'
            when m.is_balance or f.period_start is null then 'other'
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
    left join {{ ref('label_exceptions') }} x on x.cik = f.cik and x.label = f.label
    where f.unit = 'USD'
        -- debt is added up from pieces, so a bad piece has to go completely
        and not (m.metric like 'debt%' and x.label is not null)
        and f.value is not null
        and f.form in ('10-K', '10-K/A', '10-KT', '10-KT/A', '10-Q', '10-Q/A')
),

-- filings sometimes disagree by a few days on when a period ended, so go with the usual date
end_dates as (
    select cik, period_end, count(*) as uses
    from facts
    where period_type in ('quarter', 'year')
    group by 1, 2
),

usual_dates as (
    select distinct on (a.cik, a.period_end)
        a.cik, a.period_end, b.period_end as usual_end
    from end_dates a
    join end_dates b
        on b.cik = a.cik and b.period_end between a.period_end - 10 and a.period_end + 10
    order by a.cik, a.period_end, b.uses desc, b.period_end desc
)

select
    f.cik,
    f.metric,
    case
        when x.label is not null then 9
        -- a total far below the other revenue labels is really some small part of revenue,
        -- general mills for example tags the sales of a joint venture this way
        when f.label = 'Revenues' and f.value between 0 and 0.36 * max(f.value) over (
            partition by f.cik, f.metric, f.period_type, f.period_start, f.period_end
        ) then 9
        -- a zero under one debt label shouldn't hide a real number under the next
        when f.metric like 'debt%' and f.value = 0 then f.priority + 20
        else f.priority
    end as priority,
    f.in_final,
    f.label,
    -- oracle tagged full years as quarters for a while
    case
        when f.period_type = 'quarter' and f.value <> 0 and exists (
            select 1 from facts y
            where y.cik = f.cik and y.metric = f.metric
                and y.period_type = 'year' and y.period_end = f.period_end and y.value = f.value
        ) then 'other'
        else f.period_type
    end as period_type,
    f.period_start,
    case when f.period_type in ('quarter', 'year') then u.usual_end else f.period_end end
        as period_end,
    f.value,
    f.accn,
    f.form,
    f.filed
from facts f
left join usual_dates u using (cik, period_end)
left join {{ ref('label_exceptions') }} x on x.cik = f.cik and x.label = f.label
