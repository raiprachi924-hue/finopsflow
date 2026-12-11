-- Star schema built from raw_focus_clean (all columns are real FOCUS columns from the dataset).
-- Cost measures: EffectiveCost (amortized, net of credits/discounts) is the primary FinOps measure;
-- BilledCost, ContractedCost, ListCost are kept alongside. All amounts are in BillingCurrency (USD only in this data).

DROP VIEW IF EXISTS v_cost_dedup;
DROP VIEW IF EXISTS v_cost;
DROP TABLE IF EXISTS fact_cost;
DROP TABLE IF EXISTS dim_provider;
DROP TABLE IF EXISTS dim_service;
DROP TABLE IF EXISTS dim_region;
DROP TABLE IF EXISTS dim_charge;
DROP TABLE IF EXISTS dim_date;

-- Cloud provider
CREATE TABLE dim_provider AS
SELECT row_number() OVER (ORDER BY ProviderName, InvoiceIssuerName, PublisherName) AS provider_key,
       ProviderName, InvoiceIssuerName, PublisherName
FROM (SELECT DISTINCT ProviderName, InvoiceIssuerName, PublisherName FROM raw_focus_clean);

-- Cloud service (a service name is only unique within a provider)
CREATE TABLE dim_service AS
SELECT row_number() OVER (ORDER BY ProviderName, ServiceName, ServiceCategory) AS service_key,
       ProviderName, ServiceName, ServiceCategory
FROM (SELECT DISTINCT ProviderName, ServiceName, ServiceCategory FROM raw_focus_clean);

-- Region (RegionId is optional in FOCUS; missing values are grouped under the label '(not specified)')
CREATE TABLE dim_region AS
SELECT row_number() OVER (ORDER BY RegionId, RegionName) AS region_key, RegionId, RegionName
FROM (SELECT DISTINCT coalesce(RegionId,'(not specified)') AS RegionId, coalesce(RegionName,'(not specified)') AS RegionName FROM raw_focus_clean);

-- Charge type
CREATE TABLE dim_charge AS
SELECT row_number() OVER (ORDER BY ChargeCategory, ChargeFrequency, PricingCategory) AS charge_key,
       ChargeCategory, ChargeFrequency, PricingCategory
FROM (SELECT DISTINCT ChargeCategory, coalesce(ChargeFrequency,'(not specified)') AS ChargeFrequency,
             coalesce(PricingCategory,'(not specified)') AS PricingCategory FROM raw_focus_clean);

-- Date / time (UTC calendar day of ChargePeriodStart)
CREATE TABLE dim_date AS
SELECT d AS date_key, year(d) AS year, month(d) AS month, date_trunc('month', d)::DATE AS month_start,
       strftime(d, '%Y-%m') AS year_month, dayofmonth(d) AS day_of_month, isodow(d) AS iso_day_of_week,
       dayname(d) AS day_name
FROM (SELECT DISTINCT CAST(ChargePeriodStart AS DATE) AS d FROM raw_focus_clean);

-- Fact: one row per FOCUS charge line. is_duplicate = 2nd+ copy of a row identical in every business column
-- (only the source row id differs). Duplicates are flagged, not deleted, so nothing is silently lost.
CREATE TABLE fact_cost AS
WITH r AS (
  SELECT *,
         row_number() OVER (PARTITION BY {DEDUP_COLS} ORDER BY x_SourceRowId) > 1 AS is_duplicate
  FROM raw_focus_clean)
SELECT r.x_SourceRowId AS cost_line_id,
       p.provider_key, s.service_key, g.region_key, c.charge_key,
       CAST(r.ChargePeriodStart AS DATE) AS date_key,
       r.ChargePeriodStart, r.ChargePeriodEnd, r.BillingPeriodStart, r.BillingPeriodEnd,
       r.BillingCurrency, r.EffectiveCost, r.BilledCost, r.ContractedCost, r.ListCost,
       r.ConsumedQuantity, r.ConsumedUnit, r.PricingQuantity, r.PricingUnit,
       r.BillingAccountId, r.SubAccountId, r.SubAccountName, r.ResourceId, r.ResourceType, r.SkuId,
       r.ChargeDescription, r.Tags, r.x_QualityFlags, r.is_duplicate
FROM r
JOIN dim_provider p ON p.ProviderName=r.ProviderName AND p.InvoiceIssuerName=r.InvoiceIssuerName AND p.PublisherName=r.PublisherName
JOIN dim_service  s ON s.ProviderName=r.ProviderName AND s.ServiceName=r.ServiceName AND s.ServiceCategory=r.ServiceCategory
JOIN dim_region   g ON g.RegionId=coalesce(r.RegionId,'(not specified)') AND g.RegionName=coalesce(r.RegionName,'(not specified)')
JOIN dim_charge   c ON c.ChargeCategory=r.ChargeCategory AND c.ChargeFrequency=coalesce(r.ChargeFrequency,'(not specified)')
                   AND c.PricingCategory=coalesce(r.PricingCategory,'(not specified)');

-- Analytical view: fact joined to all dimensions (all rows as delivered by the cleaning module)
CREATE VIEW v_cost AS
SELECT f.*, p.ProviderName, p.InvoiceIssuerName, p.PublisherName, s.ServiceName, s.ServiceCategory,
       g.RegionId, g.RegionName, c.ChargeCategory, c.ChargeFrequency, c.PricingCategory,
       d.year, d.month, d.month_start, d.year_month, d.day_name
FROM fact_cost f
JOIN dim_provider p USING (provider_key) JOIN dim_service s USING (service_key)
JOIN dim_region g USING (region_key) JOIN dim_charge c USING (charge_key) JOIN dim_date d USING (date_key);

-- Same view without flagged duplicates (sensitivity check)
CREATE VIEW v_cost_dedup AS SELECT * FROM v_cost WHERE NOT is_duplicate;
