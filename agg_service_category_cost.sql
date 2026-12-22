{{ config(materialized='table') }}

select
    service_category,
    billing_currency,
    count(*) as charge_line_count,
    count(distinct account_id) as account_count,
    sum(effective_cost)::decimal(18, 2) as total_effective_cost
from {{ ref('stg_focus_billing') }}
group by service_category, billing_currency
