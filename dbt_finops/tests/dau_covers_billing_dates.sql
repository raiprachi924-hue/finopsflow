-- Fails (returns rows) for any billing date that has no daily active users data.
select distinct f.charge_date
from {{ ref('fct_daily_cost') }} as f
left join {{ ref('daily_active_users') }} as d
    on d.activity_date = f.charge_date
where d.activity_date is null
