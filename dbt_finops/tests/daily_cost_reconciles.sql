-- A daily roll-up must preserve every staging row and its total cost.
with source_totals as (
    select billing_currency, count(*) as row_count, sum(effective_cost) as amount
    from {{ ref('stg_focus_billing') }}
    group by billing_currency
),
daily_totals as (
    select billing_currency, sum(charge_line_count) as row_count,
           sum(total_effective_cost) as amount
    from {{ ref('fct_daily_cost') }}
    group by billing_currency
)
select s.billing_currency
from source_totals s
left join daily_totals d using (billing_currency)
where d.row_count is null
   or s.row_count <> d.row_count
   or abs(s.amount - d.amount) > 0.01
