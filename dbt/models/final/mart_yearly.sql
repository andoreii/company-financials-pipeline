-- one company and fiscal year, with balance sheet numbers from the last day of the year
{% set metrics = [
    'revenue', 'gross_profit', 'operating_income', 'net_income', 'operating_cash_flow',
    'capital_spending', 'total_assets', 'total_liabilities', 'shareholder_equity', 'cash', 'debt'
] %}
with years as (
    select distinct cik, ticker, period_end
    from {{ ref('fct_financials') }}
    where period_type = 'year' and metric in ('revenue', 'net_income')
),

wide as (
    select
        y.cik,
        y.ticker,
        y.period_end,
        {% for m in metrics %}
        max(f.value_latest) filter (where f.metric = '{{ m }}') as {{ m }}{{ "," if not loop.last }}
        {% endfor %}
    from years y
    join {{ ref('fct_financials') }} f
        on f.cik = y.cik and f.period_end = y.period_end and f.period_type in ('year', 'instant')
    group by 1, 2, 3
),

ratios as (
    select
        *,
        gross_profit / nullif(revenue, 0) as gross_margin,
        operating_income / nullif(revenue, 0) as operating_margin,
        net_income / nullif(revenue, 0) as net_margin,
        operating_cash_flow - capital_spending as free_cash_flow,
        -- the ratio means nothing when equity is negative
        case when shareholder_equity > 0 then debt / shareholder_equity end as debt_to_equity
    from wide
)

select
    r.*,
    p.period_end as previous_period_end,
    case when p.revenue > 0 then r.revenue / p.revenue - 1 end as revenue_growth,
    r.gross_margin - p.gross_margin as gross_margin_change,
    r.operating_margin - p.operating_margin as operating_margin_change,
    r.net_margin - p.net_margin as net_margin_change,
    r.debt - p.debt as debt_change
from ratios r
left join ratios p
    on p.cik = r.cik and p.period_end between r.period_end - 380 and r.period_end - 350
