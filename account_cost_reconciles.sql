-- Account aggregation must reconcile to the staging model by currency.
with source_totals as (
    select billing_currency, count(*) as row_count, sum(effective_cost) as amount
    from {{ ref('stg_focus_billing') }} group by billing_currency
),
account_totals as (
    select billing_currency, sum(charge_line_count) as row_count,
           sum(total_effective_cost) as amount
    from {{ ref('agg_account_cost') }} group by billing_currency
)
select s.billing_currency
from source_totals s
left join account_totals a using (billing_currency)
where a.row_count is null
   or s.row_count <> a.row_count
   or abs(s.amount - a.amount) > 0.01
