{#- Measures shared by all three aggregations, so their definitions cannot drift apart.
    Sums are not rounded: round only when presenting, so roll-ups reconcile exactly. -#}
{% macro cost_measures() %}
    count(*) as charge_line_count,
    count(*) filter (where is_duplicate) as duplicate_line_count,
    sum(effective_cost) as total_effective_cost,
    sum(billed_cost) as total_billed_cost,
    sum(contracted_cost) as total_contracted_cost,
    sum(list_cost) as total_list_cost,
    coalesce(sum(effective_cost) filter (where effective_cost > 0), 0) as positive_effective_cost,
    coalesce(sum(effective_cost) filter (where effective_cost < 0), 0) as negative_effective_cost,
    coalesce(sum(effective_cost) filter (where is_duplicate), 0) as duplicate_effective_cost,
    cast(avg(effective_cost) as decimal(28, 11)) as average_line_cost
{% endmacro %}
