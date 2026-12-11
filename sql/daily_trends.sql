-- name: daily_expenditure
SELECT date_key AS day, round(sum(EffectiveCost),2) AS effective_cost,
       round(sum(sum(EffectiveCost)) OVER (ORDER BY date_key),2) AS cumulative_cost
FROM v_cost GROUP BY date_key ORDER BY date_key;

-- name: daily_expenditure_by_provider
SELECT date_key AS day, ProviderName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 1,2;
