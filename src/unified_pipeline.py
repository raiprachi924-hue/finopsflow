"""Combine standardized cloud billing files into unified Parquet."""

import argparse
import hashlib
import json

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from .batch_processor import (
    process_billing_file,
    shift_source_ids
)
from .provider_detector import detect_file_provider
from .focus_schema import OUT_SCHEMA, QUARANTINE_SCHEMA
from .quarantine import DETAILED_QUARANTINE_SCHEMA


def file_hash(path):
    """Calculate a file fingerprint without loading it into memory."""

    digest = hashlib.sha256()

    with open(path, "rb") as source:

        while True:

            block = source.read(1024 * 1024)

            if not block:
                break

            digest.update(block)

    return digest.hexdigest()


def append_parquet(
    path,
    writer,
    schema,
    offset,
    batch_size
):

    parquet = pq.ParquetFile(path)

    if not parquet.schema_arrow.equals(
        schema,
        check_metadata=False
    ):

        raise ValueError(
            f"Unexpected Parquet schema: {path}"
        )

    for batch in parquet.iter_batches(
        batch_size=batch_size
    ):

        table = pa.Table.from_batches([batch])

        table = shift_source_ids(
            table,
            offset
        )

        writer.write_table(
            table.cast(schema)
        )


def run_unified(
    inputs,
    out_dir="data/unified",
    batch_size=10000,
    strict_focus=False,
    azure_cost_basis="legacy"
):

    if batch_size <= 0:
        raise ValueError(
            "Batch size must be greater than zero"
        )

    paths = [Path(path).resolve() for path in inputs]

    if not paths:
        raise ValueError(
            "At least one billing input is required"
        )

    seen = set()

    # Reject identical input files.
    for path in paths:

        if not path.is_file():
            raise FileNotFoundError(
                f"Billing file not found: {path}"
            )

        fingerprint = file_hash(path)

        if fingerprint in seen:
            raise ValueError(
                f"Duplicate billing input: {path.name}"
            )

        seen.add(fingerprint)

    out_dir = Path(out_dir)

    out_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    report = {
        "files_processed": 0,
        "rows_in": 0,
        "rows_kept": 0,
        "rows_quarantined": 0,
        "strict_focus": strict_focus,
        "azure_cost_basis": azure_cost_basis,
        "sources": []
    }

    reason_counts = Counter()

    filenames = {
        "good": "unified_focus.parquet",
        "bad": "unified_quarantine.parquet",
        "details": "unified_quarantine_details.parquet",
        "report": "unified_report.json"
    }

    with TemporaryDirectory(dir=out_dir) as temp:

        temp = Path(temp)

        with (
            pq.ParquetWriter(
                temp / filenames["good"],
                OUT_SCHEMA,
                compression="zstd"
            ) as good_writer,

            pq.ParquetWriter(
                temp / filenames["bad"],
                QUARANTINE_SCHEMA,
                compression="zstd"
            ) as bad_writer,

            pq.ParquetWriter(
                temp / filenames["details"],
                DETAILED_QUARANTINE_SCHEMA,
                compression="zstd"
            ) as detail_writer
        ):

            for index, path in enumerate(paths):

                provider = detect_file_provider(
                    str(path)
                ).lower()

                source_dir = temp / f"source_{index}"

                basis = (
                    azure_cost_basis
                    if provider == "azure"
                    else "legacy"
                )

                stats = process_billing_file(
                    input_path=path,
                    out_dir=source_dir,
                    batch_size=batch_size,
                    strict_focus=strict_focus,
                    cost_basis=basis
                )

                offset = report["rows_in"]

                append_parquet(
                    source_dir / f"{provider}_focus.parquet",
                    good_writer,
                    OUT_SCHEMA,
                    offset,
                    batch_size
                )

                append_parquet(
                    source_dir / f"{provider}_quarantine.parquet",
                    bad_writer,
                    QUARANTINE_SCHEMA,
                    offset,
                    batch_size
                )

                append_parquet(
                    source_dir / f"{provider}_quarantine_details.parquet",
                    detail_writer,
                    DETAILED_QUARANTINE_SCHEMA,
                    offset,
                    batch_size
                )

                report["sources"].append({
                    "file": path.name,
                    "provider": provider,
                    "rows_in": stats["rows_in"],
                    "rows_kept": stats["rows_kept"],
                    "rows_quarantined": stats["rows_quarantined"],
                    "source_row_start": (
                        offset + 1 if stats["rows_in"] else None
                    ),
                    "source_row_end": (
                        offset + stats["rows_in"]
                        if stats["rows_in"] else None
                    )
                })

                report["files_processed"] += 1

                report["rows_in"] += stats["rows_in"]

                report["rows_kept"] += stats["rows_kept"]

                report["rows_quarantined"] += (
                    stats["rows_quarantined"]
                )

                reason_counts.update(
                    stats["rejection_reasons"]
                )

        if (
            report["rows_in"]
            != report["rows_kept"] + report["rows_quarantined"]
        ):

            raise ValueError(
                "Unified row reconciliation failed"
            )

        report["rejection_reasons"] = dict(
            reason_counts
        )

        (temp / filenames["report"]).write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        # Publish completed files.
        for filename in filenames.values():

            (temp / filename).replace(
                out_dir / filename
            )

    return report


def main():

    parser = argparse.ArgumentParser(
        description="FinOpsFlow unified billing pipeline"
    )

    parser.add_argument(
        "--inputs",
        nargs="+",
        required=True
    )

    parser.add_argument(
        "--out-dir",
        default="data/unified"
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=10000
    )

    parser.add_argument(
        "--strict-focus",
        action="store_true"
    )

    parser.add_argument(
        "--azure-cost-basis",
        choices=["legacy", "actual", "amortized"],
        default="legacy"
    )

    args = parser.parse_args()

    try:

        report = run_unified(
            inputs=args.inputs,
            out_dir=args.out_dir,
            batch_size=args.batch_size,
            strict_focus=args.strict_focus,
            azure_cost_basis=args.azure_cost_basis
        )

    except (ValueError, OSError) as exc:

        parser.exit(
            status=1,
            message=f"FinOpsFlow error: {exc}\n"
        )

    print("===== FINOPSFLOW UNIFIED PIPELINE =====")
    print(f"Files processed: {report['files_processed']}")
    print(f"Total rows: {report['rows_in']}")
    print(f"Valid rows: {report['rows_kept']}")
    print(f"Quarantined rows: {report['rows_quarantined']}")
    print(f"Output directory: {args.out_dir}")


if __name__ == "__main__":
    main()