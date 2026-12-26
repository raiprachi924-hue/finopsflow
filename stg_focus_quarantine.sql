-- Grain: one row per rejected charge line. For audit only; no marts depend on this model.

select
    cast(x_SourceRowId as varchar) as charge_line_id,
    {{ clean_label('ProviderName') }} as provider_name,
    upper(nullif(trim(BillingCurrency), '')) as billing_currency,
    cast(EffectiveCost as decimal(28, 11)) as effective_cost,
    x_RejectReasons as reject_reasons

from {{ source('focus', 'focus_quarantine') }}
