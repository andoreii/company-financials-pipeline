-- companies split debt across several labels, so add the pieces up
with pieces as (
    select
        cik,
        period_end,
        {% for piece in ['long', 'long_and_current', 'current_all', 'long_due', 'short', 'combined'] %}
        max(value_first_reported) filter (where metric = 'debt_{{ piece }}') as {{ piece }}_first,
        max(value_latest) filter (where metric = 'debt_{{ piece }}') as {{ piece }}_latest,
        {% endfor %}
        min(first_filed_date) as first_filed_date,
        (array_agg(first_accn order by first_filed_date))[1] as first_accn,
        max(latest_filed_date) as latest_filed_date,
        (array_agg(latest_accn order by latest_filed_date desc))[1] as latest_accn
    from {{ ref('int_reported') }}
    where metric like 'debt\_%'
    group by 1, 2
),

added as (
    select
        cik,
        period_end,
        {% for v in ['first', 'latest'] %}
        coalesce(
            -- targa has its own label for the part due soon, but its total includes it.
            -- a total that's a lot bigger is usually fair value or face value, so skip those
            case
                when coalesce(current_all_{{ v }}, long_due_{{ v }}, short_{{ v }}) is null
                    and long_and_current_{{ v }} between 1.01 * long_{{ v }} and 1.1 * long_{{ v }}
                then long_and_current_{{ v }}
            end,
            long_{{ v }} + coalesce(
                current_all_{{ v }},
                -- ibm tags the same number as both, so only count it once
                case
                    when long_due_{{ v }} = short_{{ v }} then short_{{ v }}
                    else coalesce(long_due_{{ v }}, 0) + coalesce(short_{{ v }}, 0)
                end
            ),
            long_and_current_{{ v }} + coalesce(short_{{ v }}, 0),
            combined_{{ v }}
        ) as value_{{ v }},
        {% endfor %}
        first_filed_date,
        first_accn,
        latest_filed_date,
        latest_accn
    from pieces
)

select * from added where value_latest is not null
