import shutil

from decimal import Decimal
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest

from src.focus_schema import COST, OUT_SCHEMA
from src.focus_input import map_focus, parse_decimal
from src.mappings.aws import map_aws
from src.mappings.run import read_raw
from src.batch_processor import process_billing_file
from src.unified_pipeline import run_unified


FIXTURES = Path(__file__).parent / "fixtures"

AWS_FILE = FIXTURES / "aws_cur_sample.csv"
AZURE_FILE = FIXTURES / "azure_cost_details_sample.csv"


def create_focus_sample(path):

    raw = read_raw(AWS_FILE).iloc[[0]].copy()

    table = map_aws(raw)

    focus = table.to_pandas()

    # Use a separate billing account for the test source.
    focus["BillingAccountId"] = "independent-test-account"

    focus["BilledCost"] = "0.12345678901"
    focus["EffectiveCost"] = "0.12345678901"
    focus["BillingCurrency"] = "usd"

    focus.to_csv(path, index=False)

    return path


# Test 1: Preserve decimal precision
def test_decimal_precision():

    result = parse_decimal(
        "0.12345678901",
        COST
    )

    assert result == Decimal("0.12345678901")


# Tests 2-5: Invalid decimal values
@pytest.mark.parametrize(
    "value",
    [
        "invalid",
        "NaN",
        "Infinity",
        "0.123456789012"
    ]
)
def test_invalid_decimal_values(value):

    assert parse_decimal(value, COST) is None


# Test 6: Existing FOCUS mapping
def test_existing_focus_mapping(tmp_path):

    source = create_focus_sample(
        tmp_path / "focus_sample.csv"
    )

    raw = read_raw(source)

    table = map_focus(raw)

    assert table.schema.equals(OUT_SCHEMA)

    assert table["BillingCurrency"][0].as_py() == "USD"

    assert (
        table["BilledCost"][0].as_py()
        == Decimal("0.12345678901")
    )


# Test 7: FOCUS batch processing
def test_focus_batch_processing(tmp_path):

    source = create_focus_sample(
        tmp_path / "focus_sample.csv"
    )

    report = process_billing_file(
        source,
        out_dir=tmp_path / "results",
        batch_size=1
    )

    assert report["provider"] == "focus"
    assert report["rows_in"] == 1
    assert report["rows_kept"] == 1
    assert report["rows_quarantined"] == 0


# Test 8: Unified AWS and Azure dataset
def test_unified_aws_azure(tmp_path):

    report = run_unified(
        [AWS_FILE, AZURE_FILE],
        out_dir=tmp_path,
        batch_size=5
    )

    assert report["files_processed"] == 2
    assert report["rows_in"] == 27
    assert report["rows_kept"] == 25
    assert report["rows_quarantined"] == 2

    kept = pq.read_table(
        tmp_path / "unified_focus.parquet"
    )

    quarantined = pq.read_table(
        tmp_path / "unified_quarantine.parquet"
    )

    assert kept.schema.equals(OUT_SCHEMA)

    ids = (
        kept["x_SourceRowId"].to_pylist()
        + quarantined["x_SourceRowId"].to_pylist()
    )

    assert sorted(ids) == list(range(1, 28))

    assert (
        tmp_path / "unified_quarantine_details.parquet"
    ).exists()

    assert (
        tmp_path / "unified_report.json"
    ).exists()


# Test 9: Unified AWS, Azure and existing FOCUS input
def test_all_three_input_formats(tmp_path):

    focus_file = create_focus_sample(
        tmp_path / "focus_sample.csv"
    )

    report = run_unified(
        [
            AWS_FILE,
            AZURE_FILE,
            focus_file
        ],
        out_dir=tmp_path / "results",
        batch_size=5
    )

    assert report["files_processed"] == 3
    assert report["rows_in"] == 28
    assert report["rows_kept"] == 26
    assert report["rows_quarantined"] == 2


# Test 10: Detect identical billing files
def test_duplicate_input_files(tmp_path):

    duplicate = tmp_path / "aws_duplicate.csv"

    shutil.copyfile(
        AWS_FILE,
        duplicate
    )

    with pytest.raises(ValueError, match="Duplicate billing input"):

        run_unified(
            [AWS_FILE, duplicate],
            out_dir=tmp_path / "results"
        )


# Test 11: Reject an empty input list
def test_empty_input_list(tmp_path):

    with pytest.raises(ValueError, match="At least one"):

        run_unified(
            [],
            out_dir=tmp_path
        )


# Test 12: DuckDB OLAP compatibility
def test_duckdb_unified_parquet(tmp_path):

    run_unified(
        [AWS_FILE, AZURE_FILE],
        out_dir=tmp_path,
        batch_size=5
    )

    parquet_file = tmp_path / "unified_focus.parquet"

    with duckdb.connect(":memory:") as conn:

        result = conn.execute(
            """
            SELECT
                ProviderName,
                COUNT(*) AS total_records
            FROM read_parquet(?)
            GROUP BY ProviderName
            """,
            [str(parquet_file)]
        ).fetchall()

    assert dict(result) == {
        "AWS": 13,
        "Microsoft": 12
    }