{{ config(materialized='table') }}

with daily_users as (

    select
        activity_date,

        sum(
            case
                when user_tier = 'free'
                then active_users
                else 0
            end
        ) as free_active_users,

        sum(
            case
                when user_tier = 'premium'
                then active_users
                else 0
            end
        ) as premium_active_users,

        sum(active_users) as total_active_users

    from {{ ref('stg_unit_economics_users') }}

    group by activity_date

),

daily_costs as (

    select *
    from {{ ref('fct_daily_shared_cost') }}

)

select
    coalesce(
        costs.charge_date,
        users.activity_date
    ) as activity_date,

    costs.billing_currency,

    users.free_active_users,
    users.premium_active_users,
    users.total_active_users,

    costs.compute_cost,
    costs.database_cost,
    costs.total_shared_cost,
    costs.shared_charge_line_count,

    case
        when users.activity_date is null
            then 'missing_user_activity'

        when costs.charge_date is null
            then 'missing_shared_cost'

        when users.total_active_users is null
            then 'missing_user_count'

        when users.total_active_users = 0
            then 'zero_active_users'

        else 'ready_for_allocation'
    end as join_status

from daily_costs as costs

full outer join daily_users as users

    on costs.charge_date = users.activity_date