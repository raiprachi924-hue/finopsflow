{{ config(materialized='view') }}

with user_activity as (

    select
        cast(activity_date as date) as activity_date,
        lower(trim(user_tier)) as user_tier,
        cast(active_users as bigint) as active_users

    from {{ ref('daily_active_users') }}

)

select
    activity_date,
    user_tier,
    active_users,

    sum(active_users) over (
        partition by activity_date
    ) as total_daily_active_users

from user_activity