"""Shared paths and DuckDB connection helper (no hardcoded absolute paths)."""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
CLEANED_DIR = ROOT / "data" / "focus"          # output of Module 1 (src/pipeline.py)
PARQUET_DIR = ROOT / "data" / "parquet"
DB_PATH = ROOT / "database" / "finops.duckdb"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"

# cleaned input -> parquet output (table name used in DuckDB)
DATASETS = {
    "focus_clean": "valid rows used for all expenditure analysis",
    "focus_quarantine": "rows rejected by validation; loaded for audit only, never counted as spend",
}


def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Reusable connection to database/finops.duckdb. Timestamps are handled in UTC."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=read_only)
    con.execute("SET TimeZone='UTC'")
    return con


def split_sql(text: str):
    """Yield (name, statement) from a .sql file. A '-- name: x' comment names the next statement."""
    name, buf = None, []
    for line in text.splitlines():
        if line.startswith("-- name:"):
            name = line.split(":", 1)[1].strip()
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt.replace(";", "").strip():
                yield name, stmt
            name, buf = None, []
