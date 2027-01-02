{{ config(materialized='view') }}

-- Preserve the full source cost precision.
-- Keep allocation dimensions separate from Week 3 models.

select
    cast(x_SourceRowId as varchar)
        as charge_line_id,

    cast(
        ChargePeriodStart at time zone 'UTC'
        as date
    ) as charge_date,

    nullif(trim(ProviderName), '')
        as provider_name,

    nullif(trim(BillingAccountId), '')
        as billing_account_id,

    nullif(trim(BillingAccountName), '')
        as billing_account_name,

    nullif(trim(SubAccountId), '')
        as sub_account_id,

    nullif(trim(SubAccountName), '')
        as sub_account_name,

    nullif(trim(ServiceCategory), '')
        as service_category,

    nullif(trim(ServiceName), '')
        as service_name,

    nullif(trim(ResourceId), '')
        as resource_id,

    nullif(trim(ResourceName), '')
        as resource_name,

    nullif(trim(RegionId), '')
        as region_id,

    nullif(trim(BillingCurrency), '')
        as billing_currency,

    nullif(trim(ChargeCategory), '')
        as charge_category,

    cast(EffectiveCost as decimal(28, 11))
        as effective_cost,

    cast(BilledCost as decimal(28, 11))
        as billed_cost,

    cast(ContractedCost as decimal(28, 11))
        as contracted_cost,

    cast(ListCost as decimal(28, 11))
        as list_cost,

    ConsumedQuantity
        as consumed_quantity,

    nullif(trim(ConsumedUnit), '')
        as consumed_unit,

    PricingQuantity
        as pricing_quantity,

    nullif(trim(PricingUnit), '')
        as pricing_unit,

    Tags as resource_tags,

    x_QualityFlags as quality_flags

from read_parquet(
    '../data/parquet/focus_clean.parquet'
)