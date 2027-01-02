{{ config(materialized='table') }}

with shared_costs as (

    select
        charge_date,
        billing_currency,
        effective_cost,
        lower(trim(service_category)) as service_category

    from {{ ref('stg_focus_billing') }}

    where lower(trim(service_category)) in (
        'compute',
        'databases'
    )

)

select
    charge_date,
    billing_currency,

    sum(
        case
            when service_category = 'compute'
            then effective_cost
            else 0
        end
    ) as compute_cost,

    sum(
        case
            when service_category = 'databases'
            then effective_cost
            else 0
        end
    ) as database_cost,

    sum(effective_cost) as total_shared_cost,

    count(*) as shared_charge_line_count

from shared_costs

group by charge_date, billing_currency