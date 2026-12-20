"""Financial cost reconciliation for FinOpsFlow."""

import argparse
import json

from decimal import Decimal, localcontext
from pathlib import Path

import duckdb
import pandas as pd

from .focus_schema import COST
from .focus_input import parse_decimal
from .mappings.common import norm


ZERO = Decimal("0")
TOLERANCE = Decimal("0.000000001")


def source_costs(row, provider, basis):
    """Derive comparable costs from original billing fields."""

    row = {
        norm(key): value
        for key, value in row.items()
    }

    def text(name):

        value = row.get(norm(name))

        if pd.isna(value):
            return ""

        return str(value).strip()

    def cost(name):

        return parse_decimal(
            text(name),
            COST
        )

    if provider == "aws":

        billed = cost("lineItem/UnblendedCost")
        line_type = text("lineItem/LineItemType")

        if line_type == "DiscountedUsage":

            effective = cost(
                "reservation/EffectiveCost"
            )

        elif line_type == "SavingsPlanCoveredUsage":

            effective = cost(
                "savingsPlan/SavingsPlanEffectiveCost"
            )

        elif line_type == "RIFee":

            upfront = cost(
                "reservation/UnusedAmortizedUpfrontFeeForBillingPeriod"
            )

            recurring = cost(
                "reservation/UnusedRecurringFee"
            )

            effective = (
                upfront + recurring
                if upfront is not None and recurring is not None
                else None
            )

        elif line_type == "SavingsPlanRecurringFee":

            total = cost(
                "savingsPlan/TotalCommitmentToDate"
            )

            used = cost(
                "savingsPlan/UsedCommitment"
            )

            effective = (
                total - used
                if total is not None and used is not None
                else None
            )

        elif line_type in (
            "SavingsPlanNegation",
            "SavingsPlanUpfrontFee"
        ):

            effective = ZERO if billed is not None else None

        elif line_type == "Usage":

            effective = billed

        else:

            # Some charge types require additional context.
            effective = None

        return billed, effective

    if provider == "azure":

        amount = cost("costInBillingCurrency")

        pricing = text("pricingModel")
        charge = text("chargeType")

        committed = (
            pricing in ("Reservation", "SavingsPlan")
            or charge in (
                "UnusedReservation",
                "UnusedSavingsPlan"
            )
        )

        if not committed:
            return amount, amount

        if basis == "actual":

            effective = (
                ZERO
                if charge == "Purchase" and amount is not None
                else None
            )

            return amount, effective

        if basis == "amortized":

            return None, (
                amount if charge != "Purchase" else None
            )

        # Legacy sources do not identify an authoritative
        # cost basis for commitment-related charges.
        return None, None

    if provider == "focus":

        return (
            cost("BilledCost"),
            cost("EffectiveCost")
        )

    raise ValueError(
        f"Unsupported source provider: {provider}"
    )
def source_identity(row, provider):
    """Read the provider and currency directly from source data."""

    row = {
        norm(key): value
        for key, value in row.items()
    }

    def text(name):

        value = row.get(norm(name))

        if pd.isna(value):
            return ""

        return str(value).strip()

    if provider == "aws":

        cloud = "AWS"
        currency = text("lineItem/CurrencyCode")

    elif provider == "azure":

        cloud = "Microsoft"

        if "billingcurrencycode" in row:
            currency = text("BillingCurrencyCode")
        else:
            currency = text("BillingCurrency")

    else:

        cloud = text("ProviderName")
        currency = text("BillingCurrency")

    return (
        cloud or "(missing)",
        currency.upper() or "(missing)"
    )

def new_group():

    return {
        "rows": 0,
        "source_known_rows": 0,
        "output_known_rows": 0,
        "compared_rows": 0,
        "mismatched_rows": 0,
        "accepted_cost": ZERO,
        "quarantined_cost": ZERO,
        "source_known_cost": ZERO,
        "compared_source_cost": ZERO,
        "compared_output_cost": ZERO
    }


def reconcile(
    inputs,
    unified_dir,
    batch_size=10000
):

    if batch_size <= 0:
        raise ValueError("Batch size must be positive")

    unified_dir = Path(unified_dir)

    manifest = json.loads(
        (unified_dir / "unified_report.json").read_text(
            encoding="utf-8"
        )
    )

    sources = manifest["sources"]
    inputs = [Path(path) for path in inputs]

    if len(inputs) != len(sources):
        raise ValueError(
            "Input files do not match unified report"
        )

    basis = manifest["azure_cost_basis"]

    good = unified_dir / "unified_focus.parquet"

    bad = unified_dir / "unified_quarantine.parquet"

    groups = {}

    offset = 0

    total_input = 0

    query = """
        SELECT *
        FROM (
            SELECT
                x_SourceRowId AS row_id,
                ProviderName,
                BillingCurrency,
                BilledCost,
                EffectiveCost,
                'accepted' AS state
            FROM read_parquet(?)

            UNION ALL

            SELECT
                x_SourceRowId AS row_id,
                ProviderName,
                BillingCurrency,
                BilledCost,
                EffectiveCost,
                'quarantined' AS state
            FROM read_parquet(?)
        ) AS records
        WHERE row_id BETWEEN ? AND ?
        ORDER BY row_id
    """

    with localcontext() as context:

        context.prec = 60

        with duckdb.connect(":memory:") as conn:

            for path, source in zip(inputs, sources):

                if path.name != source["file"]:
                    raise ValueError(
                        "Source filename or order differs from manifest"
                    )

                provider = source["provider"]

                source_rows = 0

                with pd.read_csv(
                    path,
                    dtype=str,
                    keep_default_na=False,
                    na_values=[""],
                    chunksize=batch_size
                ) as reader:

                    for raw in reader:

                        size = len(raw)

                        if size == 0:
                            continue

                        start = offset + 1
                        end = offset + size

                        result = conn.execute(
                            query,
                            [
                                str(good),
                                str(bad),
                                start,
                                end
                            ]
                        ).fetchall()

                        ids = [
                            record[0]
                            for record in result
                        ]

                        if ids != list(range(start, end + 1)):
                            raise ValueError(
                                "Missing or duplicate unified row IDs"
                            )

                        original = raw.to_dict(
                            orient="records"
                        )

                        for raw_row, output in zip(
                            original,
                            result
                        ):

                            (
                                row_id,
                                cloud,
                                currency,
                                billed,
                                effective,
                                state
                            ) = output
                            expected_cloud, expected_currency = source_identity(
                                raw_row,
                                provider
                            )

                            if (
                                (cloud or "(missing)") != expected_cloud
                                or
                                (currency or "(missing)") != expected_currency
                            ):
                                raise ValueError(
                                    f"Provider or currency mismatch at row {row_id}"
                                )
                            expected = source_costs(
                                raw_row,
                                provider,
                                basis
                            )

                            metrics = [
                                ("BilledCost", expected[0], billed),
                                ("EffectiveCost", expected[1], effective)
                            ]

                            for metric, source_value, value in metrics:

                                key = (
                                    path.name,
                                    basis if provider == "azure" else provider,
                                    cloud or "(missing)",
                                    currency or "(missing)",
                                    metric
                                )

                                group = groups.setdefault(
                                    key,
                                    new_group()
                                )

                                group["rows"] += 1

                                if source_value is not None:

                                    group["source_known_rows"] += 1
                                    group["source_known_cost"] += source_value

                                if value is not None:

                                    group["output_known_rows"] += 1

                                    if state == "accepted":

                                        group["accepted_cost"] += value

                                    else:

                                        group["quarantined_cost"] += value

                                if (
                                    source_value is not None
                                    and value is not None
                                ):

                                    group["compared_rows"] += 1

                                    group["compared_source_cost"] += (
                                        source_value
                                    )

                                    group["compared_output_cost"] += value

                                    if abs(source_value - value) > TOLERANCE:

                                        group["mismatched_rows"] += 1

                        offset += size
                        source_rows += size
                        total_input += size

                if source_rows != source["rows_in"]:

                    raise ValueError(
                        "Source row count differs from manifest"
                    )

            output_rows = conn.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM read_parquet(?))
                    +
                    (SELECT COUNT(*) FROM read_parquet(?))
                """,
                [str(good), str(bad)]
            ).fetchone()[0]

            if output_rows != total_input:

                raise ValueError(
                    "Unified output row count mismatch"
                )

        results = []

        for key, group in sorted(groups.items()):

            filename, cost_basis, cloud, currency, metric = key

            if group["mismatched_rows"]:

                status = "mismatch"

            elif group["compared_rows"] != group["rows"]:

                status = "incomplete"

            else:

                status = "matched"

            result = {
                "source_file": filename,
                "cost_basis": cost_basis,
                "provider": cloud,
                "currency": currency,
                "metric": metric,
                **group,
                "compared_difference": (
                    group["compared_source_cost"]
                    - group["compared_output_cost"]
                ),
                "status": status
            }

            results.append(result)

    report = {
        "rows_reconciled": total_input,
        "groups": results,
        "full_financial_match": bool(results) and all(
            group["status"] == "matched"
            for group in results
        )
    }

    output = unified_dir / "cost_reconciliation.json"

    output.write_text(
        json.dumps(
            report,
            indent=2,
            default=str
        ),
        encoding="utf-8"
    )

    return report


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--inputs",
        nargs="+",
        required=True
    )

    parser.add_argument(
        "--unified-dir",
        required=True
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=10000
    )

    args = parser.parse_args()

    report = reconcile(
        args.inputs,
        args.unified_dir,
        args.batch_size
    )

    print("===== FINOPSFLOW COST RECONCILIATION =====")

    print(
        f"Rows reconciled: {report['rows_reconciled']}"
    )

    for group in report["groups"]:

        print(
            f"{group['provider']} | "
            f"{group['currency']} | "
            f"{group['metric']} | "
            f"Difference: {group['compared_difference']} | "
            f"{group['status']}"
        )

    print(
        f"Full financial match: "
        f"{report['full_financial_match']}"
    )

    print("Cost reconciliation report saved successfully.")


if __name__ == "__main__":
    main()