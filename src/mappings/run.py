"""Map, validate and quarantine raw AWS and Azure billing files."""

import argparse
import json

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from . import MAPPERS
from ..focus_schema import (
    OUT_SCHEMA,
    QUARANTINE_SCHEMA
)
from ..pipeline import validate_table
from ..rules import build_rules
from ..quarantine import (
    build_quarantine_details,
    summarize_quarantine
)


def map_and_validate(
    raw: pd.DataFrame,
    provider: str,
    lenient: bool = False,
    *,
    strict_focus: bool = False,
    cost_basis: str = "legacy"
):

    if provider not in MAPPERS:
        raise ValueError(
            f"Unsupported cloud provider: {provider}"
        )

    if provider == "azure":
        table = MAPPERS[provider](
            raw,
            cost_basis=cost_basis
        )
    else:
        if cost_basis != "legacy":
            raise ValueError(
                "Azure cost basis options apply only to Azure"
            )

        table = MAPPERS[provider](
            raw,
            strict_commitments=strict_focus
        )

    rules = build_rules(
        lenient=lenient,
        strict_focus=strict_focus
    )

    return validate_table(
        table,
        rules,
        strict_schema=strict_focus
    )


def read_raw(path) -> pd.DataFrame:

    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        na_values=[""]
    )


def run_provider(
    input_path,
    provider,
    out_dir="data/mapped",
    lenient=False,
    strict_focus=False,
    cost_basis="legacy"
):

    input_path = Path(input_path)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Billing file not found: {input_path}"
        )

    raw = read_raw(input_path)

    kept, quarantined, counts = map_and_validate(
        raw,
        provider,
        lenient,
        strict_focus=strict_focus,
        cost_basis=cost_basis
    )

    detailed = build_quarantine_details(
        raw=raw,
        quarantined=quarantined,
        source_file=str(input_path),
        provider=provider
    )

    summary = summarize_quarantine(quarantined)

    report = {
        "provider": provider,
        "source_file": input_path.name,
        "rows_in": len(raw),
        "rows_kept": kept.num_rows,
        "rows_quarantined": summary["rows_quarantined"],
        "rejection_reasons": summary["reason_counts"],
        "rule_violations": counts,
        "strict_focus": strict_focus,
        "cost_basis": cost_basis
    }

    if len(raw) != kept.num_rows + quarantined.num_rows:
        raise ValueError(
            "Row reconciliation failed"
        )

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    pq.write_table(
        kept.cast(OUT_SCHEMA),
        out / f"{provider}_focus.parquet",
        compression="zstd"
    )

    pq.write_table(
        quarantined.cast(QUARANTINE_SCHEMA),
        out / f"{provider}_quarantine.parquet",
        compression="zstd"
    )

    pq.write_table(
        detailed,
        out / f"{provider}_quarantine_details.parquet",
        compression="zstd"
    )

    report_path = out / f"{provider}_quarantine_report.json"

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    return report


def main():

    ap = argparse.ArgumentParser()

    ap.add_argument(
        "--provider",
        choices=sorted(MAPPERS),
        required=True
    )

    ap.add_argument(
        "--input",
        required=True
    )

    ap.add_argument(
        "--out-dir",
        default="data/mapped"
    )

    ap.add_argument(
        "--lenient",
        action="store_true"
    )

    ap.add_argument(
        "--strict-focus",
        action="store_true"
    )

    ap.add_argument(
        "--cost-basis",
        choices=["legacy", "actual", "amortized"],
        default="legacy"
    )

    args = ap.parse_args()

    try:
        report = run_provider(
            input_path=args.input,
            provider=args.provider,
            out_dir=args.out_dir,
            lenient=args.lenient,
            strict_focus=args.strict_focus,
            cost_basis=args.cost_basis
        )

    except (ValueError, OSError) as exc:
        ap.exit(
            status=1,
            message=f"FinOpsFlow error: {exc}\n"
        )

    print("===== FINOPSFLOW QUARANTINE SUMMARY =====")

    print(f"Provider: {report['provider']}")
    print(f"Rows processed: {report['rows_in']}")
    print(f"Valid rows: {report['rows_kept']}")
    print(f"Quarantined rows: {report['rows_quarantined']}")

    print("\nRejection reasons:")

    for reason, count in report["rejection_reasons"].items():
        print(f"  {reason}: {count}")

    print(f"\nFiles saved to: {args.out_dir}")


if __name__ == "__main__":
    main()