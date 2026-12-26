{% macro clean_label(column) -%}
    coalesce(nullif(trim({{ column }}), ''), '(not specified)')
{%- endmacro %}
