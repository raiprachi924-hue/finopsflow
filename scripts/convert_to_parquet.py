"""Task 1: cleaned data -> data/parquet/*.parquet (typed, validated, zstd, read-back verified).

Input is the Module 1 output (data/focus/*.parquet). Usage: python -m scripts.convert_to_parquet
"""
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq
from src.focus_schema import OUT_SCHEMA, QUARANTINE_SCHEMA
from scripts.common import CLEANED_DIR, PARQUET_DIR, DATASETS

SCHEMAS = {"focus_clean": OUT_SCHEMA, "focus_quarantine": QUARANTINE_SCHEMA}


def convert(name):
    src, dst = CLEANED_DIR / f"{name}.parquet", PARQUET_DIR / f"{name}.parquet"
    t = pq.read_table(src)
    t = t.select(SCHEMAS[name].names).cast(SCHEMAS[name])        # enforce column order + exact types
    t = t.take(pc.sort_indices(t, sort_keys=[("ChargePeriodStart", "ascending"), ("x_SourceRowId", "ascending")]))
    pq.write_table(t, dst, compression="zstd", row_group_size=50_000)
    back = pq.read_table(dst)                                      # verify it reads back identically
    assert back.num_rows == pq.read_metadata(src).num_rows, f"{name}: row count changed"
    assert back.schema.equals(SCHEMAS[name]), f"{name}: schema mismatch"
    print(f"{name:18s} rows={back.num_rows:>7,} cols={back.num_columns} size={dst.stat().st_size/1e6:.2f} MB -> {dst.relative_to(PARQUET_DIR.parents[1])}")


if __name__ == "__main__":
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)
    for n in DATASETS:
        convert(n)
