-- Task 8: service-wise expenditure. A service = ProviderName + ServiceName (82 services).
-- Some services are tagged with more than one ServiceCategory in the source (e.g. EC2 compute vs EBS storage
-- charges), so categories are listed rather than used as a grouping key.
-- name: service_expenditure
SELECT ProviderName, ServiceName,
       string_agg(DISTINCT ServiceCategory, ' | ') AS service_categories,
       round(sum(EffectiveCost),2) AS effective_cost,
       round(100 * sum(EffectiveCost) / sum(sum(EffectiveCost)) OVER (), 2) AS pct_of_total,
       count(*) AS charge_lines
FROM v_cost GROUP BY ProviderName, ServiceName
ORDER BY sum(EffectiveCost) DESC, ServiceName;

-- name: most_expensive_service
SELECT ProviderName, ServiceName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 3 DESC LIMIT 1;

-- Least expensive = lowest NET cost (can be negative because of credits); see zero/negative list below.
-- name: least_expensive_service
SELECT ProviderName, ServiceName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 3 ASC, 2 LIMIT 1;

-- Least expensive among services with positive net cost
-- name: least_expensive_positive_service
SELECT ProviderName, ServiceName, round(sum(EffectiveCost),6) AS effective_cost
FROM v_cost GROUP BY 1,2 HAVING sum(EffectiveCost) > 0 ORDER BY 3 ASC, 2 LIMIT 1;

-- name: top10_services
SELECT ProviderName, ServiceName, round(sum(EffectiveCost),2) AS effective_cost
FROM v_cost GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10;

-- Provider and service cost comparison: each service's share within its own provider
-- name: provider_service_comparison
SELECT ProviderName, ServiceName, round(sum(EffectiveCost),2) AS effective_cost,
       round(100 * sum(EffectiveCost) / sum(sum(EffectiveCost)) OVER (PARTITION BY ProviderName), 2) AS pct_of_provider,
       rank() OVER (PARTITION BY ProviderName ORDER BY sum(EffectiveCost) DESC) AS rank_in_provider
FROM v_cost GROUP BY 1,2 QUALIFY rank_in_provider <= 5 ORDER BY 1, 5;

-- name: service_category_expenditure
SELECT ServiceCategory, round(sum(EffectiveCost),2) AS effective_cost,
       round(100 * sum(EffectiveCost) / sum(sum(EffectiveCost)) OVER (), 2) AS pct_of_total
FROM v_cost GROUP BY 1 ORDER BY 2 DESC;
