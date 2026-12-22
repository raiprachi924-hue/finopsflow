-- Service-category aggregation must reconcile to the staging model by currency.
with source_totals as (
    select billing_currency, count(*) as row_count, sum(effective_cost) as amount
    from {{ ref('stg_focus_billing') }} group by billing_currency
),
category_totals as (
    select billing_currency, sum(charge_line_count) as row_count,
           sum(total_effective_cost) as amount
    from {{ ref('agg_service_category_cost') }} group by billing_currency
)
select s.billing_currency
from source_totals s
left join category_totals c using (billing_currency)
where c.row_count is null
   or s.row_count <> c.row_count
   or abs(s.amount - c.amount) > 0.01
