-- companies split debt across several labels, so add the pieces up:
-- the long-term part, the part of it due within a year, and short-term borrowing
{% set pieces = ['long', 'convertible', 'long_and_due', 'total_with_due', 'current', 'due', 'maturing',
                 'short', 'paper', 'bank', 'notes', 'combined'] %}
with reported as (
    select
        *,
        min(first_filed_date) filter (
            where metric in ('debt_long', 'debt_convertible', 'debt_long_and_due',
                             'debt_total_with_due', 'debt_combined')
        ) over (partition by cik, period_end) as long_filed
    from {{ ref('int_reported') }}
    where metric like 'debt\_%'
),

-- the first total shouldn't include a label that only shows up in a later filing
values as (
    select cik, metric, period_end, 'first' as version, value_first_reported as value,
        first_filed_date as filed, first_accn as accn
    from reported where first_filed_date <= long_filed
    union all
    select cik, metric, period_end, 'latest', value_latest, latest_filed_date, latest_accn
    from reported
),

pieces as (
    select
        cik,
        period_end,
        version,
        {% for piece in pieces %}
        max(value) filter (where metric = 'debt_{{ piece }}') as {{ piece }},
        {% endfor %}
        min(filed) as first_filed,
        max(filed) as last_filed,
        (array_agg(accn order by filed))[1] as first_accn,
        (array_agg(accn order by filed desc))[1] as last_accn
    from values
    group by 1, 2, 3
),

short_term as (
    select
        *,
        -- caterpillar uses the 12 month maturities label on its balance sheet. for others it's
        -- a footnote, and total long-term debt already includes it
        coalesce(due, case
            when current is null and long_and_due is null then maturing
        end) as due_soon,
        -- short-term borrowing usually includes commercial paper already, bank loans are separate
        case
            when abs(bank - greatest(short, paper)) <= 0.015 * bank then bank
            else coalesce(greatest(short, paper), 0) + coalesce(bank, 0)
        end
        -- notes payable is often a repeat of one of the others
        + case
            when notes is null
                or abs(notes - due) <= 0.015 * notes
                or abs(notes - short) <= 0.015 * notes
                or abs(notes - paper) <= 0.015 * notes
                or abs(notes - bank) <= 0.015 * notes then 0
            else notes
        end as borrowed
    from pieces
),

current_part as (
    select
        *,
        case
            -- one label for everything current is best, unless it's clearly too small
            when current >= 0.5 * greatest(due, short, paper, bank, notes)
                or (current is not null and greatest(due, short, paper, bank, notes) is null) then current
            when current is not null then greatest(due, short, paper, bank, notes)
            -- dover and others put the part due within a year inside short-term borrowing
            when borrowed > 0 and (
                abs(borrowed - due_soon) <= 0.015 * borrowed
                or abs(borrowed - due_soon - paper) <= 0.015 * borrowed
            ) then borrowed
            else coalesce(due_soon, 0) + borrowed
        end as current_total
    from short_term
),

debt as (
    select
        *,
        coalesce(
            -- targa has its own label for the part due soon, but its total includes it.
            -- a total that's a lot bigger is usually fair value or face value, so skip those
            case
                when coalesce(current, due_soon, short, paper, bank, notes) is null
                    and long_and_due between 1.01 * long and 1.1 * long
                then long_and_due
            end,
            case when long > 0 or convertible is null then long + current_total end,
            -- convertible notes on their own can leave out other loans
            case
                when combined >= convertible then combined
                when combined is not null then convertible + combined
                else convertible + current_total
            end,
            total_with_due + borrowed,
            -- without a separate long-term label, this one usually is the long-term part
            case when combined >= long_and_due then combined end,
            long_and_due + current_total,
            combined
        ) as value
    from current_part
)

select
    f.cik,
    f.period_end,
    f.value as value_first,
    f.first_filed as first_filed_date,
    f.first_accn,
    l.value as value_latest,
    l.last_filed as latest_filed_date,
    l.last_accn as latest_accn
from debt f
join debt l using (cik, period_end)
where f.version = 'first' and l.version = 'latest'
    and f.value is not null and l.value is not null
