-- balance sheets where assets are more than 1% away from liabilities plus equity
-- first reported values, so both sides come from the same filing
with sheets as (
    select
        cik,
        period_end,
        {% for m in ['total_assets', 'total_liabilities', 'shareholder_equity',
                     'equity_with_minority', 'minority_interest', 'temporary_equity'] %}
        max(value_first_reported) filter (where metric = '{{ m }}') as {{ m }}{{ "," if not loop.last }}
        {% endfor %}
    from {{ ref('int_reported') }}
    where period_type = 'instant'
    group by 1, 2
),

checked as (
    select
        *,
        total_assets - total_liabilities - coalesce(temporary_equity, 0) - coalesce(
            equity_with_minority, shareholder_equity + coalesce(minority_interest, 0)
        ) as gap
    from sheets
)

select c.ticker, s.*, s.gap / nullif(s.total_assets, 0) as gap_share
from checked s
join {{ ref('dim_company') }} c using (cik)
where abs(s.gap) > 0.01 * s.total_assets
