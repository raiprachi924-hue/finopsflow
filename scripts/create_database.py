"""Task 2: create database/finops.duckdb (fresh) and prove the shared connection works."""
from scripts.common import DB_PATH, get_connection

if __name__ == "__main__":
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    for p in (DB_PATH, DB_PATH.with_suffix(".duckdb.wal")):
        p.unlink(missing_ok=True)                                  # rebuild from scratch => no duplicate loads
    con = get_connection()
    print("DuckDB", con.execute("select version()").fetchone()[0], "->", DB_PATH)
    con.close()
