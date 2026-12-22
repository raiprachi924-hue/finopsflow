{{ config(materialized='table') }}

-- Grain: one row per charge date and billing currency.
-- Keep currency in the grain so costs in different currencies
-- are never added together.

select
    charge_date,
    billing_currency,
    count(*) as charge_line_count,
    sum(effective_cost)::decimal(18, 2) as total_effective_cost,
    avg(effective_cost)::decimal(18, 6) as average_line_cost
from {{ ref('stg_focus_billing') }}
group by
    charge_date,
    billing_currency
