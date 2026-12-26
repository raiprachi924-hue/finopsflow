-- Grain: one row per FOCUS service category and billing currency.

select
    md5(concat_ws('|', service_category, billing_currency)) as service_category_cost_key,
    service_category,
    billing_currency,
    count(distinct charge_date) as active_days,
    count(distinct provider_name) as provider_count,
    count(distinct (provider_name, service_name)) as service_count,
    count(distinct (provider_name, sub_account_id)) as sub_account_count,
    {{ cost_measures() }}
from {{ ref('stg_focus_billing') }}
group by service_category, billing_currency
