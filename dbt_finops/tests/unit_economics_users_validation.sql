with user_activity as (

    select *
    from {{ ref('stg_unit_economics_users') }}

),

invalid_records as (

    select
        activity_date,
        user_tier,
        'Invalid user activity record' as issue

    from user_activity

    where activity_date is null
       or user_tier is null
       or user_tier not in ('free', 'premium')
       or active_users is null
       or active_users < 0
       or total_daily_active_users is null
       or total_daily_active_users < active_users

),

duplicate_records as (

    select
        activity_date,
        user_tier,
        'Duplicate date and user tier' as issue

    from user_activity

    group by activity_date, user_tier

    having count(*) > 1

)

select * from invalid_records

union all

select * from duplicate_records