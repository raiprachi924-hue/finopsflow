"""Batch processing for large FinOpsFlow billing datasets."""

import argparse
import json

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .provider_detector import detect_file_provider
from .mappings.run import map_and_validate
from .focus_schema import OUT_SCHEMA, QUARANTINE_SCHEMA

from .focus_input import map_focus
from .pipeline import validate_table
from .rules import build_rules

from .quarantine import (
    DETAILED_QUARANTINE_SCHEMA,
    build_quarantine_details,
    summarize_quarantine
)


def shift_source_ids(table, offset):
    """Convert batch-local row IDs into file-wide row IDs."""

    index = table.schema.get_field_index(
        "x_SourceRowId"
    )

    shifted = pc.add(
        table["x_SourceRowId"],
        pa.scalar(offset, type=pa.int64())
    )

    return table.set_column(
        index,
        table.schema.field(index),
        shifted
    )


def process_billing_file(
    input_path,
    out_dir="data/batched",
    batch_size=10000,
    strict_focus=False,
    cost_basis="legacy"
):

    # Validate batch size.
    if batch_size <= 0:
        raise ValueError(
            "Batch size must be greater than zero"
        )

    input_path = Path(input_path)

    # Validate input file.
    if not input_path.is_file():
        raise FileNotFoundError(
            f"Billing file not found: {input_path}"
        )

    # Automatically detect AWS, Azure or FOCUS.
    provider = detect_file_provider(
        str(input_path)
    ).lower()

    if provider not in ("aws", "azure", "focus"):
        raise ValueError(
            f"Unsupported billing provider: {provider}"
        )

    if provider != "azure" and cost_basis != "legacy":
        raise ValueError(
            "Azure cost basis options apply only to Azure"
        )

    out_dir = Path(out_dir)

    out_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Initialize processing statistics.
    stats = {
        "provider": provider,
        "source_file": input_path.name,
        "batch_size": batch_size,
        "batches_processed": 0,
        "rows_in": 0,
        "rows_kept": 0,
        "rows_quarantined": 0,
        "strict_focus": strict_focus,
        "cost_basis": cost_basis
    }

    reason_counts = Counter()
    rule_counts = Counter()

    filenames = {
        "good": f"{provider}_focus.parquet",
        "bad": f"{provider}_quarantine.parquet",
        "details": f"{provider}_quarantine_details.parquet",
        "report": f"{provider}_batch_report.json"
    }

    # Temporary files prevent publishing incomplete results.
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

            # Read billing data in smaller batches.
            with pd.read_csv(
                input_path,
                dtype=str,
                keep_default_na=False,
                na_values=[""],
                chunksize=batch_size
            ) as reader:

                for raw_batch in reader:

                    if raw_batch.empty:
                        continue

                    raw_batch = raw_batch.reset_index(
                        drop=True
                    )

                    offset = stats["rows_in"]

                    # Existing standardized FOCUS input.
                    if provider == "focus":

                        mapped = map_focus(raw_batch)

                        kept, quarantined, counts = validate_table(
                            mapped,
                            build_rules(
                                strict_focus=strict_focus
                            ),
                            strict_schema=strict_focus
                        )

                    # Raw AWS or Azure billing input.
                    else:

                        kept, quarantined, counts = map_and_validate(
                            raw_batch,
                            provider,
                            strict_focus=strict_focus,
                            cost_basis=cost_basis
                        )

                    # Preserve original rejected records.
                    details = build_quarantine_details(
                        raw=raw_batch,
                        quarantined=quarantined,
                        source_file=str(input_path),
                        provider=provider,
                        row_offset=offset
                    )

                    # Prevent duplicate source IDs.
                    kept = shift_source_ids(
                        kept,
                        offset
                    )

                    quarantined = shift_source_ids(
                        quarantined,
                        offset
                    )

                    details = shift_source_ids(
                        details,
                        offset
                    )

                    # Write accepted records.
                    good_writer.write_table(
                        kept.cast(OUT_SCHEMA)
                    )

                    # Write rejected records.
                    bad_writer.write_table(
                        quarantined.cast(
                            QUARANTINE_SCHEMA
                        )
                    )

                    # Write detailed quarantine records.
                    detail_writer.write_table(
                        details.cast(
                            DETAILED_QUARANTINE_SCHEMA
                        )
                    )

                    summary = summarize_quarantine(
                        quarantined
                    )

                    # Update batch statistics.
                    stats["batches_processed"] += 1

                    stats["rows_in"] += len(
                        raw_batch
                    )

                    stats["rows_kept"] += (
                        kept.num_rows
                    )

                    stats["rows_quarantined"] += (
                        quarantined.num_rows
                    )

                    reason_counts.update(
                        summary["reason_counts"]
                    )

                    rule_counts.update(counts)

        # Verify that no source rows disappeared.
        if (
            stats["rows_in"]
            != stats["rows_kept"] + stats["rows_quarantined"]
        ):

            raise ValueError(
                "Batch row reconciliation failed"
            )

        stats["rejection_reasons"] = dict(
            reason_counts
        )

        stats["rule_violations"] = dict(
            rule_counts
        )

        # Save the processing report.
        (temp / filenames["report"]).write_text(
            json.dumps(stats, indent=2),
            encoding="utf-8"
        )

        # Publish completed output files.
        for filename in filenames.values():

            (temp / filename).replace(
                out_dir / filename
            )

    return stats


def main():

    parser = argparse.ArgumentParser(
        description="FinOpsFlow billing batch processor"
    )

    parser.add_argument(
        "--input",
        required=True
    )

    parser.add_argument(
        "--out-dir",
        default="data/batched"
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
        "--cost-basis",
        choices=["legacy", "actual", "amortized"],
        default="legacy"
    )

    args = parser.parse_args()

    try:

        stats = process_billing_file(
            input_path=args.input,
            out_dir=args.out_dir,
            batch_size=args.batch_size,
            strict_focus=args.strict_focus,
            cost_basis=args.cost_basis
        )

    except (ValueError, OSError) as exc:

        parser.exit(
            status=1,
            message=f"FinOpsFlow error: {exc}\n"
        )

    print("===== FINOPSFLOW BATCH PROCESSING =====")
    print(f"Provider: {stats['provider']}")
    print(f"Batch size: {stats['batch_size']}")
    print(f"Batches processed: {stats['batches_processed']}")
    print(f"Rows processed: {stats['rows_in']}")
    print(f"Valid rows: {stats['rows_kept']}")
    print(f"Quarantined rows: {stats['rows_quarantined']}")
    print(f"Output directory: {args.out_dir}")


if __name__ == "__main__":
    main()