-- Grain: one row per FOCUS charge line.
-- Renames to snake_case, fixes types, labels missing dimension values and
-- flags exact duplicates (same definition as sql/schema.sql: flagged, not deleted).

{% set business_columns = [
    'AvailabilityZone', 'BilledCost', 'BillingAccountId', 'BillingAccountName', 'BillingCurrency',
    'BillingPeriodEnd', 'BillingPeriodStart', 'ChargeCategory', 'ChargeClass', 'ChargeDescription',
    'ChargeFrequency', 'ChargePeriodEnd', 'ChargePeriodStart', 'CommitmentDiscountCategory',
    'CommitmentDiscountId', 'CommitmentDiscountName', 'CommitmentDiscountStatus',
    'CommitmentDiscountType', 'ConsumedQuantity', 'ConsumedUnit', 'ContractedCost',
    'ContractedUnitPrice', 'EffectiveCost', 'InvoiceIssuerName', 'ListCost', 'ListUnitPrice',
    'PricingCategory', 'PricingQuantity', 'PricingUnit', 'ProviderName', 'PublisherName', 'RegionId',
    'RegionName', 'ResourceId', 'ResourceName', 'ResourceType', 'ServiceCategory', 'ServiceName',
    'SkuId', 'SkuPriceId', 'SubAccountId', 'SubAccountName', 'Tags'
] %}

with source as (

    select * from {{ source('focus', 'focus_clean') }}

),

flagged as (

    select
        *,
        row_number() over (
            partition by {{ business_columns | join(', ') }}
            order by x_SourceRowId
        ) > 1 as is_duplicate
    from source

)

select
    cast(x_SourceRowId as varchar) as charge_line_id,

    -- timezone('UTC', ...) makes the calendar day independent of the machine's timezone
    cast(timezone('UTC', ChargePeriodStart) as date) as charge_date,
    timezone('UTC', ChargePeriodStart) as charge_period_start_utc,
    timezone('UTC', ChargePeriodEnd) as charge_period_end_utc,
    cast(timezone('UTC', BillingPeriodStart) as date) as billing_period_start_date,
    cast(timezone('UTC', BillingPeriodEnd) as date) as billing_period_end_date,

    {{ clean_label('ProviderName') }} as provider_name,
    {{ clean_label('BillingAccountId') }} as billing_account_id,
    {{ clean_label('BillingAccountName') }} as billing_account_name,
    {{ clean_label('SubAccountId') }} as sub_account_id,
    {{ clean_label('SubAccountName') }} as sub_account_name,
    {{ clean_label('ServiceCategory') }} as service_category,
    {{ clean_label('ServiceName') }} as service_name,
    {{ clean_label('RegionId') }} as region_id,
    {{ clean_label('RegionName') }} as region_name,
    {{ clean_label('ChargeCategory') }} as charge_category,
    {{ clean_label('ChargeFrequency') }} as charge_frequency,
    {{ clean_label('PricingCategory') }} as pricing_category,
    nullif(trim(ResourceId), '') as resource_id,
    nullif(trim(ResourceType), '') as resource_type,
    nullif(trim(SkuId), '') as sku_id,
    Tags as tags_json,

    upper(trim(BillingCurrency)) as billing_currency,
    cast(EffectiveCost as decimal(28, 11)) as effective_cost,
    cast(BilledCost as decimal(28, 11)) as billed_cost,
    cast(ContractedCost as decimal(28, 11)) as contracted_cost,
    cast(ListCost as decimal(28, 11)) as list_cost,

    x_QualityFlags as quality_flags,
    is_duplicate

from flagged
