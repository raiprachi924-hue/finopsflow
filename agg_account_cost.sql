{{ config(materialized='table') }}

-- Grain: one row per billing account and billing currency.
-- Currency is part of the grain to avoid combining unlike currencies.

select
    account_id,
    billing_currency,
    count(*) as charge_line_count,
    count(distinct charge_date) as active_days,
    sum(effective_cost)::decimal(18, 2) as total_effective_cost
from {{ ref('stg_focus_billing') }}
group by
    account_id,
    billing_currency
