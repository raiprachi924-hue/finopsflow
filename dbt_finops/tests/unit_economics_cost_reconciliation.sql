with final_model as (

    select *
    from {{ ref('fct_unit_economics') }}

),

source_costs as (

    select
        charge_date,
        billing_currency,
        total_shared_cost,
        1 as source_present

    from {{ ref('fct_daily_shared_cost') }}

),

final_costs as (

    select
        activity_date,
        billing_currency,
        total_shared_cost,
        1 as final_present

    from final_model

    where billing_currency is not null
       or total_shared_cost is not null

),

financial_errors as (

    select
        activity_date,
        billing_currency,
        'Financial reconciliation failed' as issue

    from final_model

    where total_shared_cost is not null

    and (
        total_allocated_cost is null
        or total_unallocated_cost is null
        or total_shared_cost <>
           total_allocated_cost + total_unallocated_cost
    )

),

duplicate_records as (

    select
        activity_date,
        billing_currency,
        'Duplicate date and currency' as issue

    from final_model

    group by activity_date, billing_currency

    having count(*) > 1

),

allocation_errors as (

    select
        activity_date,
        billing_currency,
        'Invalid allocation ratio or cost' as issue

    from final_model

    where allocation_status = 'eligible'

    and (
        free_allocation_ratio is null
        or premium_allocation_ratio is null
        or free_allocation_ratio not between 0 and 1
        or premium_allocation_ratio not between 0 and 1

        or abs(
            free_allocation_ratio
            + premium_allocation_ratio - 1
        ) > 0.000001

        or free_total_allocated_cost is null
        or premium_total_allocated_cost is null

        or total_unallocated_cost is distinct from 0

        or total_allocated_cost
           is distinct from total_shared_cost
    )

),

unallocated_errors as (

    select
        activity_date,
        billing_currency,
        'Ineligible cost incorrectly allocated' as issue

    from final_model

    where allocation_status <> 'eligible'

    and total_shared_cost is not null

    and (
        total_allocated_cost is distinct from 0
        or total_unallocated_cost
           is distinct from total_shared_cost
    )

),

missing_cost_errors as (

    select
        activity_date,
        billing_currency,
        'Missing cost incorrectly populated' as issue

    from final_model

    where total_shared_cost is null

    and (
        total_allocated_cost is not null
        or total_unallocated_cost is not null
    )

),

source_errors as (

    select

        coalesce(
            source.charge_date,
            final.activity_date
        ) as activity_date,

        coalesce(
            source.billing_currency,
            final.billing_currency
        ) as billing_currency,

        'Source and final shared costs do not match'
            as issue

    from source_costs as source

    full outer join final_costs as final

        on source.charge_date
           is not distinct from final.activity_date

        and source.billing_currency
            is not distinct from final.billing_currency

    where source.source_present is null

       or final.final_present is null

       or source.total_shared_cost
          is distinct from final.total_shared_cost

)

select * from financial_errors

union all

select * from duplicate_records

union all

select * from allocation_errors

union all

select * from unallocated_errors

union all

select * from missing_cost_errors

union all

select * from source_errors