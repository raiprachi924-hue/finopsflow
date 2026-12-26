-- A charge period must end after it starts and start inside its billing period.
select charge_line_id
from {{ ref('stg_focus_billing') }}
where charge_period_end_utc <= charge_period_start_utc
   or charge_date < billing_period_start_date
   or charge_date >= billing_period_end_date
