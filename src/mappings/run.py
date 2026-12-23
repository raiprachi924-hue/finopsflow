"""Map a raw provider file to FOCUS, validate it with the project's rules, write Parquet.

Usage:
  python -m src.mappings.run --provider aws   --input tests/fixtures/aws_cur_sample.csv
  python -m src.mappings.run --provider azure --input tests/fixtures/azure_cost_details_sample.csv --lenient

Options:
  --out-dir   folder for the Parquet files (default: data/mapped)
  --lenient   keep rows with empty mandatory fields and flag them instead of quarantining
"""

import argparse
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
from . import MAPPERS
from ..focus_schema import OUT_SCHEMA, QUARANTINE_SCHEMA
from ..pipeline import validate_table
from ..rules import build_rules


def map_and_validate(raw: pd.DataFrame, provider: str, lenient: bool = False):
    table = MAPPERS[provider](raw)
    return validate_table(table, build_rules(lenient))


def read_raw(path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=sorted(MAPPERS), required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", default="data/mapped")
    ap.add_argument("--lenient", action="store_true")
    a = ap.parse_args()
    kept, quarantined, counts = map_and_validate(read_raw(a.input), a.provider, a.lenient)
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    pq.write_table(kept.cast(OUT_SCHEMA), out / f"{a.provider}_focus.parquet", compression="zstd")
    pq.write_table(quarantined.cast(QUARANTINE_SCHEMA), out / f"{a.provider}_quarantine.parquet", compression="zstd")
    print(f"{a.provider}: {kept.num_rows + quarantined.num_rows} rows mapped | kept {kept.num_rows} | quarantined {quarantined.num_rows}")
    for r in quarantined.to_pylist():
        print(f"  quarantined row {r['x_SourceRowId']}: {r['x_RejectReasons']}")
    print(f"written to {out}/")
