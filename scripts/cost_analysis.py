"""Tasks 5-8: run every query in sql/*.sql, print results, and save each result to outputs/analysis/<name>.csv."""
import pandas as pd
from scripts.common import SQL_DIR, OUT_DIR, get_connection, split_sql

FILES = ["total_expenditure", "provider_analysis", "service_analysis", "monthly_trends", "daily_trends", "additional_analysis"]
HEADLINES = {"total_expenditure": "TASK 6 - TOTAL", "provider_expenditure": "TASK 7 - PROVIDER-WISE", "service_expenditure": "TASK 8 - SERVICE-WISE"}

if __name__ == "__main__":
    out = OUT_DIR / "analysis"; out.mkdir(parents=True, exist_ok=True)
    con = get_connection(read_only=True)
    pd.set_option("display.width", 200, "display.max_columns", 20, "display.max_rows", 100, "display.max_colwidth", 60)
    n = 0
    for f in FILES:
        for name, stmt in split_sql((SQL_DIR / f"{f}.sql").read_text()):
            df = con.execute(stmt).df()
            df.to_csv(out / f"{name}.csv", index=False); n += 1
            print(f"\n=== [{f}.sql] {HEADLINES.get(name, '')} {name} ({len(df)} rows) ===")
            print(df.head(15).to_string(index=False) + ("\n..." if len(df) > 15 else ""))
    print(f"\n{n} queries executed; CSVs in {out}")
