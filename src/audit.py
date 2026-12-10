"""Mid-project audit on the REAL data, using DuckDB straight on the Parquet output.

Usage: python -m src.audit
"""
import time
import duckdb

F = "data/focus/focus_clean.parquet"
con = duckdb.connect()
con.execute("SET TimeZone='UTC'")


def show(title, sql):
    print(f"\n== {title} ==")
    print(con.execute(sql).df().to_string(index=False))


show("1. Same schema for every provider (rows and columns)",
     f"SELECT ProviderName, count(*) AS rows, count(DISTINCT ServiceName) AS services, "
     f"round(sum(EffectiveCost),2) AS effective_cost FROM '{F}' GROUP BY 1 ORDER BY 3 DESC")

show("2. Compute services from different clouds in the same shape (the normalization proof)",
     f"SELECT ProviderName, ServiceName, ServiceCategory, ChargeCategory, BillingCurrency, "
     f"round(EffectiveCost,6) AS EffectiveCost, RegionName FROM '{F}' "
     f"WHERE ChargeCategory='Usage' AND ServiceName IN ('Amazon Elastic Compute Cloud','Virtual Machines') "
     f"QUALIFY row_number() OVER (PARTITION BY ServiceName ORDER BY EffectiveCost DESC) <= 2")

show("3. Top 10 services by EffectiveCost",
     f"SELECT ProviderName, ServiceName, round(sum(EffectiveCost),2) AS effective_cost FROM '{F}' "
     f"GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10")

show("4. Spend by ServiceCategory",
     f"SELECT ServiceCategory, round(sum(EffectiveCost),2) AS effective_cost, count(*) AS rows "
     f"FROM '{F}' GROUP BY 1 ORDER BY 2 DESC")

show("5. Spend by environment tag (preview of cost allocation for Module 3)",
     f"SELECT coalesce(json_extract_string(Tags,'$.environment'),'(untagged)') AS environment, "
     f"round(sum(EffectiveCost),2) AS effective_cost, count(*) AS rows FROM '{F}' GROUP BY 1 ORDER BY 2 DESC")

show("6. Monthly EffectiveCost",
     f"SELECT date_trunc('month', ChargePeriodStart) AS month, round(sum(EffectiveCost),2) AS effective_cost "
     f"FROM '{F}' GROUP BY 1 ORDER BY 1")

t = time.time()
con.execute(f"SELECT date_trunc('month', ChargePeriodStart), sum(EffectiveCost) FROM '{F}' GROUP BY 1").fetchall()
print(f"\nMonthly aggregation query time: {time.time() - t:.3f}s")
