-- Grain: one row per provider, billing account, sub-account and billing currency.
-- Sub-account = AWS member account / Azure subscription. Sum over sub_account_id
-- to get billing-account totals.

select
    md5(concat_ws('|', provider_name, billing_account_id, sub_account_id, billing_currency)) as account_cost_key,
    provider_name,
    billing_account_id,
    max(billing_account_name) as billing_account_name,
    sub_account_id,
    max(sub_account_name) as sub_account_name,
    billing_currency,
    count(distinct charge_date) as active_days,
    count(distinct service_name) as service_count,
    {{ cost_measures() }}
from {{ ref('stg_focus_billing') }}
group by provider_name, billing_account_id, sub_account_id, billing_currency
