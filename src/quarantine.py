"""Enhanced quarantine handling for FinOpsFlow."""

import json

from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow as pa

from .focus_schema import QUARANTINE_SCHEMA


# Extended quarantine schema
DETAILED_QUARANTINE_SCHEMA = (
    QUARANTINE_SCHEMA
    .append(pa.field("x_SourceFile", pa.string()))
    .append(pa.field("x_SourceProvider", pa.string()))
    .append(pa.field("x_SourceRecordNumber", pa.int64()))
    .append(pa.field("x_RawRecord", pa.string()))
)


def build_quarantine_details(
    raw: pd.DataFrame,
    quarantined: pa.Table,
    source_file: str,
    provider: str,
    row_offset: int = 0
) -> pa.Table:
    """Attach original source records to rejected FOCUS rows."""

    if not quarantined.schema.equals(
        QUARANTINE_SCHEMA,
        check_metadata=False
    ):
        raise ValueError("Invalid quarantine schema")

    if row_offset < 0:
        raise ValueError("Row offset cannot be negative")

    row_ids = quarantined["x_SourceRowId"].to_pylist()

    positions = []

    for row_id in row_ids:

        if row_id is None:
            raise ValueError("Missing source row ID")

        if row_id < 1 or row_id > len(raw):
            raise ValueError(
                f"Invalid source row ID: {row_id}"
            )

        positions.append(row_id - 1)

    # Retrieve the original rejected billing records.
    original_rows = raw.iloc[positions]

    records = json.loads(
        original_rows.to_json(
            orient="records",
            date_format="iso",
            force_ascii=False
        )
    )

    raw_records = [
        json.dumps(
            record,
            ensure_ascii=False,
            allow_nan=False
        )
        for record in records
    ]

    n = quarantined.num_rows

    # Keep the filename without exposing the local directory.
    filename = Path(source_file).name

    result = quarantined.append_column(
        "x_SourceFile",
        pa.array([filename] * n, type=pa.string())
    )

    result = result.append_column(
        "x_SourceProvider",
        pa.array([provider] * n, type=pa.string())
    )

    result = result.append_column(
        "x_SourceRecordNumber",
        pa.array(
            [row_offset + row_id for row_id in row_ids],
            type=pa.int64()
        )
    )

    result = result.append_column(
        "x_RawRecord",
        pa.array(raw_records, type=pa.string())
    )

    return result.cast(DETAILED_QUARANTINE_SCHEMA)


def summarize_quarantine(quarantined: pa.Table) -> dict:
    """Count rejected records and individual rejection reasons."""

    reason_counts = Counter()

    for reasons in quarantined["x_RejectReasons"].to_pylist():

        if reasons:
            unique_reasons = {
                reason.strip()
                for reason in reasons.split(";")
                if reason.strip()
            }

            reason_counts.update(unique_reasons)

    return {
        "rows_quarantined": quarantined.num_rows,
        "reason_counts": dict(sorted(reason_counts.items()))
    }