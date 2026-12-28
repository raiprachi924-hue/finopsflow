{{ config(materialized='table') }}

with compute_allocation as (

    select
        *,

        case
            when allocation_status = 'eligible'

            then cast(
                round(
                    compute_cost * free_allocation_ratio,
                    6
                ) as decimal(38, 6)
            )

            else null

        end as free_allocated_compute_cost

    from {{ ref('fct_user_allocation_ratios') }}

)

select
    *,

    case
        when allocation_status = 'eligible'

        then compute_cost - free_allocated_compute_cost

        else null

    end as premium_allocated_compute_cost,

    case
        when compute_cost is null
            then null

        when allocation_status = 'eligible'
            then cast(0 as decimal(38, 6))

        else compute_cost

    end as unallocated_compute_cost

from compute_allocation