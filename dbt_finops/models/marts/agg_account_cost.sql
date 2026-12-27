{{ config(materialized='table') }}

select
    account_id,
    billing_currency,
    count(*) as charge_line_count,
    count(distinct charge_date) as active_days,
    sum(effective_cost)::decimal(18, 2) as total_effective_cost
from {{ ref('stg_focus_billing') }}
group by account_id, billing_currency
