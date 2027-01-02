{{ config(materialized='table') }}

-- Daily cloud cost aggregation by provider and service.
-- Preserve source currency and financial precision.

with allocated_charges as (

    select
        charge_date,
        provider_name,
        service_category,
        billing_currency,

        effective_cost,
        positive_effective_cost,
        credit_cost_magnitude

    from {{ ref('fct_business_unit_charge') }}

),

provider_service_costs as (

    select

        charge_date,
        provider_name,
        service_category,
        billing_currency,

        count(*) as charge_line_count,

        count(effective_cost)
            as effective_cost_count,

        count(*) filter (
            where effective_cost > 0
        ) as positive_charge_line_count,

        count(*) filter (
            where effective_cost < 0
        ) as credit_charge_line_count,

        count(*) filter (
            where effective_cost = 0
        ) as zero_cost_charge_line_count,

        count(*) filter (
            where effective_cost is null
        ) as missing_cost_charge_line_count,

        sum(positive_effective_cost)
            as gross_positive_cost,

        sum(credit_cost_magnitude)
            as total_credit_magnitude,

        sum(effective_cost)
            as net_effective_cost

    from allocated_charges

    group by
        charge_date,
        provider_name,
        service_category,
        billing_currency

)

select

    *,

    gross_positive_cost
    - total_credit_magnitude
        as reconciled_net_cost,

    case

        when effective_cost_count = 0
            then 'missing_cost_data'

        when net_effective_cost
             = gross_positive_cost
               - total_credit_magnitude

            then 'reconciled'

        else 'reconciliation_failed'

    end as reconciliation_status,

    case

        when provider_name is null
            then 'missing_provider'

        when service_category is null
            then 'missing_service_category'

        else 'complete'

    end as dimension_status

from provider_service_costs