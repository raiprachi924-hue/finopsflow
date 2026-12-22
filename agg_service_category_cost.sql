{{ config(materialized='table') }}

-- Grain: one row per service category and billing currency.
-- Currency is part of the grain to avoid combining unlike currencies.

select
    service_category,
    billing_currency,
    count(*) as charge_line_count,
    count(distinct charge_date) as active_days,
    sum(effective_cost)::decimal(18, 2) as total_effective_cost,
    avg(effective_cost)::decimal(18, 6) as average_line_cost
from {{ ref('stg_focus_billing') }}
group by
    service_category,
    billing_currency
