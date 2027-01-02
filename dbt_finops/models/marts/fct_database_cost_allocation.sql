{{ config(materialized='table') }}

with database_allocation as (

    select
        *,

        case
            when allocation_status = 'eligible'

            then cast(
                round(
                    database_cost * free_allocation_ratio,
                    6
                ) as decimal(38, 6)
            )

            else null

        end as free_allocated_database_cost

    from {{ ref('fct_compute_cost_allocation') }}

)

select
    *,

    case
        when allocation_status = 'eligible'

        then database_cost - free_allocated_database_cost

        else null

    end as premium_allocated_database_cost,

    case
        when database_cost is null
            then null

        when allocation_status = 'eligible'
            then cast(0 as decimal(38, 6))

        else database_cost

    end as unallocated_database_cost

from database_allocation