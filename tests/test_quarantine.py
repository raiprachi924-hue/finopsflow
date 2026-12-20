import json

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.mappings.common import norm
from src.mappings.run import (
    read_raw,
    map_and_validate,
    run_provider
)
from src.quarantine import (
    build_quarantine_details,
    summarize_quarantine,
    DETAILED_QUARANTINE_SCHEMA
)


FIXTURES = Path(__file__).parent / "fixtures"


def invalid_aws_record():

    raw = read_raw(
        FIXTURES / "aws_cur_sample.csv"
    ).iloc[[0]].copy()

    raw["lineItem/UnblendedCost"] = "invalid"

    kept, quarantined, counts = map_and_validate(
        raw,
        "aws"
    )

    return raw, quarantined


# Test 1: Preserve original invalid records
def test_original_record_preserved():

    raw, quarantined = invalid_aws_record()

    details = build_quarantine_details(
        raw,
        quarantined,
        "aws_sample.csv",
        "aws"
    )

    original = json.loads(
        details["x_RawRecord"][0].as_py()
    )

    assert details.num_rows == 1
    assert original["lineItem/UnblendedCost"] == "invalid"
    assert details["x_SourceFile"][0].as_py() == "aws_sample.csv"
    assert details["x_SourceProvider"][0].as_py() == "aws"

    assert details.schema.equals(
        DETAILED_QUARANTINE_SCHEMA
    )


# Test 2: Source record numbering across batches
def test_source_record_offset():

    raw, quarantined = invalid_aws_record()

    details = build_quarantine_details(
        raw,
        quarantined,
        "aws.csv",
        "aws",
        row_offset=100
    )

    assert (
        details["x_SourceRecordNumber"][0].as_py()
        == 101
    )


# Test 3: Handle empty quarantine tables
def test_empty_quarantine():

    raw = read_raw(
        FIXTURES / "aws_cur_sample.csv"
    ).iloc[[0]].copy()

    kept, quarantined, counts = map_and_validate(
        raw,
        "aws"
    )

    details = build_quarantine_details(
        raw,
        quarantined,
        "aws.csv",
        "aws"
    )

    assert details.num_rows == 0

    assert details.schema.equals(
        DETAILED_QUARANTINE_SCHEMA
    )


# Test 4: Reject invalid source row IDs
def test_invalid_source_id():

    raw, quarantined = invalid_aws_record()

    index = quarantined.schema.get_field_index(
        "x_SourceRowId"
    )

    quarantined = quarantined.set_column(
        index,
        "x_SourceRowId",
        pa.array([999], type=pa.int64())
    )

    with pytest.raises(ValueError, match="Invalid source row ID"):
        build_quarantine_details(
            raw,
            quarantined,
            "aws.csv",
            "aws"
        )


# Test 5: Reject negative row offsets
def test_negative_row_offset():

    raw, quarantined = invalid_aws_record()

    with pytest.raises(ValueError, match="Row offset"):
        build_quarantine_details(
            raw,
            quarantined,
            "aws.csv",
            "aws",
            row_offset=-1
        )


# Test 6: Count individual rejection reasons
def test_quarantine_summary():

    table = pa.table({
        "x_RejectReasons": [
            "null:BilledCost;null:EffectiveCost",
            "null:BilledCost"
        ]
    })

    report = summarize_quarantine(table)

    assert report["rows_quarantined"] == 2

    assert report["reason_counts"] == {
        "null:BilledCost": 2,
        "null:EffectiveCost": 1
    }


# Tests 7 and 8: End-to-end AWS and Azure processing
@pytest.mark.parametrize(
    "provider, filename, expected_rows",
    [
        ("aws", "aws_cur_sample.csv", 14),
        ("azure", "azure_cost_details_sample.csv", 13)
    ]
)
def test_provider_quarantine_pipeline(
    provider,
    filename,
    expected_rows,
    tmp_path
):

    report = run_provider(
        FIXTURES / filename,
        provider,
        out_dir=tmp_path
    )

    assert report["rows_in"] == expected_rows
    assert report["rows_quarantined"] == 1

    assert (
        report["rows_kept"]
        + report["rows_quarantined"]
        == expected_rows
    )

    detail_file = (
        tmp_path / f"{provider}_quarantine_details.parquet"
    )

    report_file = (
        tmp_path / f"{provider}_quarantine_report.json"
    )

    assert detail_file.exists()
    assert report_file.exists()

    details = pq.read_table(detail_file)

    assert details.num_rows == 1
    assert details.schema.equals(DETAILED_QUARANTINE_SCHEMA)


# Test 9: Missing input file handling
def test_missing_input_file(tmp_path):

    with pytest.raises(FileNotFoundError):
        run_provider(
            tmp_path / "missing.csv",
            "aws",
            out_dir=tmp_path
        )


# Test 10: Unsupported provider handling
def test_unsupported_provider():

    raw = read_raw(
        FIXTURES / "aws_cur_sample.csv"
    )

    with pytest.raises(ValueError, match="Unsupported cloud provider"):
        map_and_validate(
            raw,
            "unknown"
        )


# Test 11: Strict validation integration
def test_strict_validation_integration():

    raw = read_raw(
        FIXTURES / "aws_cur_sample.csv"
    ).iloc[[0]].copy()

    raw["lineItem/UsageAmount"] = ""

    kept, quarantined, counts = map_and_validate(
        raw,
        "aws",
        strict_focus=True
    )

    assert quarantined.num_rows == 1

    assert (
        counts["strict:usage_missing_ConsumedQuantity"]
        == 1
    )


# Test 12: Azure cost basis integration
def test_azure_cost_basis_integration():

    raw = read_raw(
        FIXTURES / "azure_cost_details_sample.csv"
    ).iloc[[0]].copy()

    raw.columns = [norm(col) for col in raw.columns]

    raw["chargetype"] = "Usage"
    raw["pricingmodel"] = "Reservation"
    raw["costinbillingcurrency"] = "0"

    kept, quarantined, counts = map_and_validate(
        raw,
        "azure",
        cost_basis="actual"
    )

    assert quarantined.num_rows == 1
    assert counts["null:EffectiveCost"] == 1
    