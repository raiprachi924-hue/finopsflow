{{ config(materialized='view') }}

-- Read the existing cleaned FOCUS Parquet directly.
-- This model uses a separate DuckDB profile and does not
-- modify the repository's existing database or pipeline.

select
    cast(x_SourceRowId as varchar) as charge_line_id,
    cast(ChargePeriodStart as date) as charge_date,
    cast(EffectiveCost as decimal(18, 6)) as effective_cost,
    cast(BillingCurrency as varchar) as billing_currency,

    coalesce(
        nullif(trim(cast(BillingAccountId as varchar)), ''),
        '(not specified)'
    ) as account_id,

    coalesce(
        nullif(trim(cast(ServiceCategory as varchar)), ''),
        '(not specified)'
    ) as service_category,

    cast(ProviderName as varchar) as provider_name,
    cast(ServiceName as varchar) as service_name

from read_parquet('../data/parquet/focus_clean.parquet')
