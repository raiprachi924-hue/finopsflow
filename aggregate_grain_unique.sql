-- Each aggregate must have exactly one row per declared dimensional grain.
select 'daily' as model_name, cast(charge_date as varchar) || '|' || billing_currency as grain
from {{ ref('fct_daily_cost') }}
group by charge_date, billing_currency having count(*) > 1
union all
select 'account' as model_name, account_id || '|' || billing_currency as grain
from {{ ref('agg_account_cost') }}
group by account_id, billing_currency having count(*) > 1
union all
select 'service_category' as model_name, service_category || '|' || billing_currency as grain
from {{ ref('agg_service_category_cost') }}
group by service_category, billing_currency having count(*) > 1
