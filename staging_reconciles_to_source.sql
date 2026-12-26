-- Staging must neither drop, duplicate nor re-value source rows.
with source as (
    select count(*) as n, sum(EffectiveCost) as effective, sum(BilledCost) as billed,
           sum(ContractedCost) as contracted, sum(ListCost) as list
    from {{ source('focus', 'focus_clean') }}
),
staging as (
    select count(*) as n, sum(effective_cost) as effective, sum(billed_cost) as billed,
           sum(contracted_cost) as contracted, sum(list_cost) as list
    from {{ ref('stg_focus_billing') }}
)
select *
from source as s
cross join staging as t
where s.n is distinct from t.n
   or s.effective is distinct from t.effective
   or s.billed is distinct from t.billed
   or s.contracted is distinct from t.contracted
   or s.list is distinct from t.list
