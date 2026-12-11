-- Task 6: total cloud expenditure. Cost column = EffectiveCost, currency = BillingCurrency (USD).
-- EffectiveCost has no NULLs in the cleaned data (validated); coalesce is kept as a safeguard.
-- name: total_expenditure
SELECT BillingCurrency,
       count(*) AS charge_lines,
       round(sum(coalesce(EffectiveCost,0)),2) AS total_effective_cost,
       round(sum(coalesce(EffectiveCost,0)) FILTER (WHERE EffectiveCost > 0),2) AS gross_charges,
       round(sum(coalesce(EffectiveCost,0)) FILTER (WHERE EffectiveCost < 0),2) AS credits_and_negative_adjustments,
       round(sum(coalesce(BilledCost,0)),2) AS total_billed_cost,
       round(sum(coalesce(ListCost,0)),2) AS total_list_cost
FROM v_cost GROUP BY BillingCurrency;

-- Duplicate sensitivity: identical charge lines (only source row id differs) are flagged, not removed.
-- name: total_expenditure_dedup_sensitivity
SELECT 'as delivered (all rows)' AS basis, count(*) AS charge_lines, round(sum(EffectiveCost),2) AS total_effective_cost FROM v_cost
UNION ALL
SELECT 'excluding flagged duplicates', count(*), round(sum(EffectiveCost),2) FROM v_cost_dedup
UNION ALL
SELECT 'difference (flagged duplicates)', count(*) FILTER (WHERE is_duplicate), round(sum(EffectiveCost) FILTER (WHERE is_duplicate),2) FROM v_cost;

-- name: total_by_charge_category
SELECT ChargeCategory, count(*) AS charge_lines, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1 ORDER BY 3 DESC;
