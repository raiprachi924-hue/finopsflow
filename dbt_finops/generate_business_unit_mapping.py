"""Generate business-unit proxy mappings from clean FOCUS data."""

import csv
import hashlib
import io
import json
from pathlib import Path

import duckdb


PROJECT_DIR = Path(__file__).resolve().parent
SOURCE_PATH = (
    PROJECT_DIR.parent
    / "data"
    / "parquet"
    / "focus_clean.parquet"
)

OUTPUT_PATH = (
    PROJECT_DIR
    / "seeds"
    / "business_unit_mapping.csv"
)

FIELD_NAMES = [
    "provider_name",
    "billing_account_id",
    "sub_account_id",
    "business_unit_id",
    "business_unit_name",
    "mapping_method",
]


def create_business_unit_id(provider, account, sub_account):
    """Create a stable identifier for a business-unit proxy."""

    key = json.dumps(
        [provider, account, sub_account],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    digest = hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()

    return f"bu_{digest}"


def generate_mapping():
    """Extract unique provider, account and sub-account keys."""

    if not SOURCE_PATH.exists():
        raise FileNotFoundError(
            f"Billing dataset not found: {SOURCE_PATH}"
        )

    con = duckdb.connect()

    try:
        rows = con.execute(
            """
            WITH allocation_keys AS (
                SELECT
                    NULLIF(TRIM(ProviderName), '') AS provider_name,
                    NULLIF(TRIM(BillingAccountId), '') AS billing_account_id,
                    NULLIF(TRIM(SubAccountId), '') AS sub_account_id

                FROM read_parquet(?)
            )

            SELECT DISTINCT
                provider_name,
                billing_account_id,
                sub_account_id

            FROM allocation_keys

            WHERE provider_name IS NOT NULL
              AND billing_account_id IS NOT NULL
              AND sub_account_id IS NOT NULL

            ORDER BY
                provider_name,
                billing_account_id,
                sub_account_id
            """,
            [str(SOURCE_PATH)],
        ).fetchall()

    finally:
        con.close()

    if not rows:
        raise ValueError("No valid allocation keys found.")

    mappings = []

    for provider, account, sub_account in rows:

        mappings.append(
            {
                "provider_name": provider,
                "billing_account_id": account,
                "sub_account_id": sub_account,
                "business_unit_id": create_business_unit_id(
                    provider,
                    account,
                    sub_account,
                ),
                "business_unit_name": (
                    f"Sub-account {sub_account} "
                    f"({provider}, account {account})"
                ),
                "mapping_method": "sub_account_proxy",
            }
        )

    return mappings


def validate_mapping(mappings):
    """Ensure that each generated allocation key is unique."""

    source_keys = set()
    business_unit_ids = set()

    for mapping in mappings:

        key = (
            mapping["provider_name"],
            mapping["billing_account_id"],
            mapping["sub_account_id"],
        )

        if key in source_keys:
            raise ValueError(
                f"Duplicate allocation key: {key}"
            )

        unit_id = mapping["business_unit_id"]

        if unit_id in business_unit_ids:
            raise ValueError(
                f"Duplicate generated unit ID: {unit_id}"
            )

        source_keys.add(key)
        business_unit_ids.add(unit_id)

    print("Mapping uniqueness validation: PASSED")


def save_mapping(mappings):
    """Write deterministic CSV without overwriting manual mappings."""

    buffer = io.StringIO(newline="")

    writer = csv.DictWriter(
        buffer,
        fieldnames=FIELD_NAMES,
        lineterminator="\n",
    )

    writer.writeheader()
    writer.writerows(mappings)

    content = buffer.getvalue().encode("utf-8")

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT_PATH.exists():

        if OUTPUT_PATH.read_text(encoding="utf-8") == content.decode("utf-8"):
            print("Existing mapping is already up to date.")
            return

        raise FileExistsError(
            "The existing mapping differs from the generated "
            "mapping. Review it before replacing it."
        )

    OUTPUT_PATH.write_bytes(content)


def main():

    print("===== BUSINESS UNIT MAPPING GENERATOR =====")

    mappings = generate_mapping()

    validate_mapping(mappings)
    save_mapping(mappings)

    providers = {
        row["provider_name"]
        for row in mappings
    }

    print(f"Cloud providers: {len(providers)}")
    print(f"Business unit proxy mappings: {len(mappings)}")
    print("Mapping method: sub_account_proxy")
    print(f"Output file: {OUTPUT_PATH.name}")
    print("Business unit mapping generation completed!")


if __name__ == "__main__":
    main()