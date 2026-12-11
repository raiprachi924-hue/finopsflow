"""Task 9: time analytical queries on the real dataset (aggregation, grouping, filtering, sorting, joins, windows).

Method: for each query, 1 cold run (new connection, first execution) + 1 warm-up + N timed runs; results are
fully materialised (fetchall) so the time includes returning rows. Wall clock via time.perf_counter().
Usage: python -m scripts.performance_test [--runs 20]
"""
import argparse, os, platform, statistics, time
import duckdb, pandas as pd
from scripts.common import OUT_DIR, PARQUET_DIR, DB_PATH, get_connection

PQ = (PARQUET_DIR / "focus_clean.parquet").as_posix()
QUERIES = [
    ("aggregation", "Total expenditure (sum/count)", "SELECT sum(EffectiveCost), count(*) FROM v_cost"),
    ("grouping", "Provider-wise expenditure", "SELECT ProviderName, sum(EffectiveCost) FROM v_cost GROUP BY 1 ORDER BY 2 DESC"),
    ("grouping+sorting", "Service-wise expenditure (provider+service), sorted", "SELECT ProviderName, ServiceName, sum(EffectiveCost) c FROM v_cost GROUP BY 1,2 ORDER BY c DESC"),
    ("filtering", "Filtered aggregate: AWS Usage charges > 0", "SELECT count(*), sum(EffectiveCost) FROM v_cost WHERE ProviderName='AWS' AND ChargeCategory='Usage' AND EffectiveCost > 0"),
    ("filtering+grouping", "Top regions for Usage charges", "SELECT RegionName, sum(EffectiveCost) c FROM v_cost WHERE ChargeCategory='Usage' GROUP BY 1 ORDER BY c DESC LIMIT 10"),
    ("grouping (date)", "Daily trend", "SELECT date_key, sum(EffectiveCost) FROM v_cost GROUP BY 1 ORDER BY 1"),
    ("grouping (date)", "Monthly trend by provider", "SELECT year_month, ProviderName, sum(EffectiveCost) FROM v_cost GROUP BY 1,2 ORDER BY 1,2"),
    ("window", "Service share within provider (window fn)", "SELECT ProviderName, ServiceName, sum(EffectiveCost) c, 100*sum(EffectiveCost)/sum(sum(EffectiveCost)) OVER (PARTITION BY ProviderName) FROM v_cost GROUP BY 1,2 ORDER BY 1, c DESC"),
    ("high-cardinality grouping", "Spend per ResourceId (top 20)", "SELECT ResourceId, sum(EffectiveCost) c FROM v_cost WHERE ResourceId IS NOT NULL GROUP BY 1 ORDER BY c DESC LIMIT 20"),
    ("full scan, sort", "Top 100 individual charge lines", "SELECT cost_line_id, EffectiveCost FROM fact_cost ORDER BY EffectiveCost DESC LIMIT 100"),
    ("json/string", "Spend by 'environment' tag (JSON extract)", "SELECT coalesce(json_extract_string(Tags,'$.environment'),'(untagged)') e, sum(EffectiveCost) FROM v_cost GROUP BY 1 ORDER BY 2 DESC"),
    ("parquet scan (no table)", "Provider-wise directly on the Parquet file", f"SELECT ProviderName, sum(EffectiveCost) FROM read_parquet('{PQ}') GROUP BY 1 ORDER BY 2 DESC"),
]


def timed(con, sql):
    t = time.perf_counter(); rows = con.execute(sql).fetchall(); return (time.perf_counter() - t) * 1000, len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", type=int, default=20); a = ap.parse_args()
    n_rows = get_connection(True).execute("SELECT count(*) FROM fact_cost").fetchone()[0]
    results = []
    for kind, label, sql in QUERIES:
        con = get_connection(read_only=True)                      # fresh connection => "cold" = first execution in session
        cold, nrows = timed(con, sql)
        timed(con, sql)                                            # warm-up
        runs = [timed(con, sql)[0] for _ in range(a.runs)]
        con.close()
        results.append(dict(query_type=kind, description=label, result_rows=nrows, first_run_ms=round(cold, 2),
                            min_ms=round(min(runs), 2), median_ms=round(statistics.median(runs), 2),
                            mean_ms=round(statistics.mean(runs), 2), max_ms=round(max(runs), 2), timed_runs=a.runs, sql=" ".join(sql.split())))
    df = pd.DataFrame(results)
    OUT_DIR.mkdir(exist_ok=True); df.to_csv(OUT_DIR / "performance_results.csv", index=False)
    env = (f"duckdb {duckdb.__version__}, python {platform.python_version()}, {platform.system()} {platform.machine()}, "
           f"{os.cpu_count()} logical CPUs, dataset {n_rows:,} fact rows, db file {DB_PATH.stat().st_size/1e6:.1f} MB")
    (OUT_DIR / "performance_environment.txt").write_text(env + "\n")
    pd.set_option("display.width", 220, "display.max_colwidth", 55)
    print(env); print(df.drop(columns="sql").to_string(index=False))
