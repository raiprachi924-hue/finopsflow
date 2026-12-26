-- A rejected row must never also be counted as spend.
select charge_line_id
from {{ ref('stg_focus_billing') }}
inner join {{ ref('stg_focus_quarantine') }} using (charge_line_id)
