-- fct_daily_cost must preserve every staging line and cost total.
{{ reconcile_to_staging('fct_daily_cost') }}
