-- name: top_regions
SELECT ProviderName, RegionName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10;

-- name: top_sub_accounts
SELECT ProviderName, SubAccountName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10;

-- Billed vs effective vs list: how much the commitments/credits/discounts reduce the bill
-- name: cost_measures_by_provider
SELECT ProviderName, round(sum(ListCost),2) AS list_cost, round(sum(ContractedCost),2) AS contracted_cost,
       round(sum(BilledCost),2) AS billed_cost, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1 ORDER BY 5 DESC;

-- name: day_of_week_pattern
SELECT iso_day_of_week, day_name, round(avg(day_cost),2) AS avg_daily_cost
FROM (SELECT date_key, dayname(date_key) AS day_name, isodow(date_key) AS iso_day_of_week, sum(EffectiveCost) AS day_cost FROM v_cost GROUP BY 1) GROUP BY 1,2 ORDER BY 1;
