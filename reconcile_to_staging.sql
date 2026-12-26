{#- Returns a row for every currency whose line count or cost totals differ from staging. -#}
{% macro reconcile_to_staging(model_name) %}

{% set measures = ['charge_line_count', 'duplicate_line_count', 'total_effective_cost',
                   'total_billed_cost', 'total_contracted_cost', 'total_list_cost'] %}

with staging as (
    select
        billing_currency,
        count(*) as charge_line_count,
        count(*) filter (where is_duplicate) as duplicate_line_count,
        sum(effective_cost) as total_effective_cost,
        sum(billed_cost) as total_billed_cost,
        sum(contracted_cost) as total_contracted_cost,
        sum(list_cost) as total_list_cost
    from {{ ref('stg_focus_billing') }}
    group by billing_currency
),

aggregated as (
    select
        billing_currency
        {% for m in measures %}, sum({{ m }}) as {{ m }}{% endfor %}
    from {{ ref(model_name) }}
    group by billing_currency
)

select billing_currency
from staging as s
full outer join aggregated as a using (billing_currency)
where
    {% for m in measures %}
    s.{{ m }} is distinct from a.{{ m }}{% if not loop.last %} or{% endif %}
    {% endfor %}

{% endmacro %}
