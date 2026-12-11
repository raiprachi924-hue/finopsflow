"""Task 3: load every Parquet file into DuckDB with CREATE TABLE AS SELECT and validate row counts."""
import pyarrow.parquet as pq
from scripts.common import PARQUET_DIR, DATASETS, get_connection

if __name__ == "__main__":
    con = get_connection()
    ok = True
    for name in DATASETS:
        f = PARQUET_DIR / f"{name}.parquet"
        con.execute(f"DROP TABLE IF EXISTS raw_{name}")           # idempotent: re-running never duplicates rows
        con.execute(f"CREATE TABLE raw_{name} AS SELECT * FROM read_parquet('{f.as_posix()}')")
        in_db = con.execute(f"SELECT count(*) FROM raw_{name}").fetchone()[0]
        in_file = pq.read_metadata(f).num_rows
        ids = con.execute(f"SELECT count(DISTINCT x_SourceRowId) FROM raw_{name}").fetchone()[0]
        status = "OK" if in_db == in_file == ids else "MISMATCH"
        ok &= status == "OK"
        print(f"raw_{name:18s} parquet={in_file:>7,} duckdb={in_db:>7,} distinct_row_ids={ids:>7,} {status}")
    con.close()
    raise SystemExit(0 if ok else 1)
