{{ config(materialized='table') }}

with allocation_eligibility as (

    select
        *,

        case

            when join_status <> 'ready_for_allocation'
                then join_status

            when free_active_users is null
                or premium_active_users is null
                or total_active_users is null
                or free_active_users < 0
                or premium_active_users < 0
                or total_active_users <= 0
                or free_active_users + premium_active_users
                   <> total_active_users

                then 'invalid_user_counts'

            else 'eligible'

        end as allocation_status

    from {{ ref('fct_unit_economics_join') }}

)

select
    *,

    case
        when allocation_status = 'eligible'

        then cast(free_active_users as double)
             / nullif(total_active_users, 0)

        else null

    end as free_allocation_ratio,

    case
        when allocation_status = 'eligible'

        then cast(premium_active_users as double)
             / nullif(total_active_users, 0)

        else null

    end as premium_allocation_ratio

from allocation_eligibility