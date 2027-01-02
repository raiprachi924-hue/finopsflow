{{ config(materialized='table') }}

with combined_costs as (

    select
        activity_date,
        billing_currency,

        free_active_users,
        premium_active_users,
        total_active_users,

        free_allocation_ratio,
        premium_allocation_ratio,

        compute_cost,
        database_cost,
        total_shared_cost,

        free_allocated_compute_cost,
        premium_allocated_compute_cost,

        free_allocated_database_cost,
        premium_allocated_database_cost,

        unallocated_compute_cost,
        unallocated_database_cost,

        free_allocated_compute_cost
        + free_allocated_database_cost
            as free_total_allocated_cost,

        premium_allocated_compute_cost
        + premium_allocated_database_cost
            as premium_total_allocated_cost,

        join_status,
        allocation_status,

        'daily_active_users' as allocation_basis

    from {{ ref('fct_database_cost_allocation') }}

)

select
    *,

    case
        when total_shared_cost is null
            then null

        else
            coalesce(free_total_allocated_cost, 0)
            + coalesce(premium_total_allocated_cost, 0)

    end as total_allocated_cost,

    case
        when total_shared_cost is null
            then null

        else
            coalesce(unallocated_compute_cost, 0)
            + coalesce(unallocated_database_cost, 0)

    end as total_unallocated_cost

from combined_costs