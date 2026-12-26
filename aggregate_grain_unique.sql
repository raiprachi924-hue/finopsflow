-- Each aggregate must have exactly one row per declared grain (checked on the columns, not the hash key).
select 'daily' as model_name
from {{ ref('fct_daily_cost') }}
group by charge_date, billing_currency
having count(*) > 1
union all
select 'account' as model_name
from {{ ref('agg_account_cost') }}
group by provider_name, billing_account_id, sub_account_id, billing_currency
having count(*) > 1
union all
select 'service_category' as model_name
from {{ ref('agg_service_category_cost') }}
group by service_category, billing_currency
having count(*) > 1
