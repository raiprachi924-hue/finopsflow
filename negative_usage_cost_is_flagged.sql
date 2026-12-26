-- Module 1 keeps negative Usage lines but must tag them.
select charge_line_id
from {{ ref('stg_focus_billing') }}
where charge_category = 'Usage'
  and effective_cost < 0
  and coalesce(quality_flags, '') not like '%consistency:negative_usage_cost%'
