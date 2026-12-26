-- Grain: one row per charge date (UTC) and billing currency.
-- Currency is part of every grain so unlike currencies are never added together.

select
    md5(concat_ws('|', cast(charge_date as varchar), billing_currency)) as daily_cost_key,
    charge_date,
    billing_currency,
    {{ cost_measures() }}
from {{ ref('stg_focus_billing') }}
group by charge_date, billing_currency
