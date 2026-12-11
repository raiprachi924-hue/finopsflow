-- Task 7: provider-wise expenditure with % contribution, highest first.
-- name: provider_expenditure
SELECT ProviderName,
       round(sum(EffectiveCost),2) AS effective_cost,
       round(100 * sum(EffectiveCost) / sum(sum(EffectiveCost)) OVER (), 2) AS pct_of_total,
       count(*) AS charge_lines,
       count(DISTINCT ServiceName) AS services
FROM v_cost GROUP BY ProviderName ORDER BY effective_cost DESC;

-- Provider x charge category (shows where credits offset usage)
-- name: provider_by_charge_category
SELECT ProviderName, ChargeCategory, round(sum(EffectiveCost),2) AS effective_cost, count(*) AS charge_lines
FROM v_cost GROUP BY 1,2 ORDER BY 1, 3 DESC;
