-- Monthly trend by ChargePeriodStart (UTC). Billing months are Sep-2024 only in this sample.
-- name: monthly_expenditure
SELECT year_month, ProviderName, round(sum(EffectiveCost),2) AS effective_cost, count(*) AS charge_lines
FROM v_cost GROUP BY 1,2 ORDER BY 1,2;

-- name: monthly_total
SELECT year_month, round(sum(EffectiveCost),2) AS effective_cost FROM v_cost GROUP BY 1 ORDER BY 1;
