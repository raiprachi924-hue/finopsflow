
import csv
import gzip
import re
from pathlib import Path


def normalize_column(column):
    return re.sub(
        r"[^a-z0-9]", "", column.strip().lower()
    )


def detect_provider(columns):

    columns = {
        normalize_column(column)
        for column in columns
    }

    signatures = {
        "aws": {
            "lineitemunblendedcost",
            "billpayeraccountid",
            "lineitemlineitemtype"
        },
        "azure": {
            "costinbillingcurrency",
            "metercategory",
            "chargetype"
        },
        "focus": {
            "providername",
            "effectivecost",
            "chargeperiodstart"
        }
    }

    matches = [
        provider
        for provider, required in signatures.items()
        if required.issubset(columns)
    ]

    if len(matches) > 1:
        raise ValueError("Ambiguous billing format")

    if not matches:
        raise ValueError(
            "Unsupported or incomplete billing format"
        )

    return matches[0]


def detect_file_provider(file_path):

    path = Path(file_path)

    opener = gzip.open if path.suffix.lower() == ".gz" else open

    with opener(
        path,
        mode="rt",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.reader(file)
        columns = next(reader, None)

    if not columns:
        raise ValueError("Empty billing file")

    return detect_provider(columns)


if __name__ == "__main__":

    files = [
        "tests/fixtures/aws_cur_sample.csv",
        "tests/fixtures/azure_cost_details_sample.csv",
        "tests/fixtures/azure_mca_style_sample.csv",
        "data/raw/focus_sample_100000.csv.gz"
    ]

    print("\n===== FINOPSFLOW PROVIDER DETECTION =====")

    for file in files:

        try:
            provider = detect_file_provider(file)
            print(f"{file} -> {provider.upper()}")

        except (ValueError, OSError) as error:
            print(f"{file} -> ERROR: {error}")
