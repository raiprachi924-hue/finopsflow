import gzip
import shutil

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from src.batch_processor import process_billing_file


FIXTURES = Path(__file__).parent / "fixtures"


# Tests 1 and 2: AWS and Azure batch processing
@pytest.mark.parametrize(
    "provider, filename, expected_rows",
    [
        ("aws", "aws_cur_sample.csv", 14),
        ("azure", "azure_cost_details_sample.csv", 13)
    ]
)
def test_provider_batch_processing(
    provider,
    filename,
    expected_rows,
    tmp_path
):

    report = process_billing_file(
        FIXTURES / filename,
        out_dir=tmp_path,
        batch_size=5
    )

    assert report["provider"] == provider
    assert report["batches_processed"] == 3
    assert report["rows_in"] == expected_rows

    assert (
        report["rows_kept"]
        + report["rows_quarantined"]
        == expected_rows
    )

    assert report["rows_quarantined"] == 1

    kept = pq.read_table(
        tmp_path / f"{provider}_focus.parquet"
    )

    quarantined = pq.read_table(
        tmp_path / f"{provider}_quarantine.parquet"
    )

    ids = (
        kept["x_SourceRowId"].to_pylist()
        + quarantined["x_SourceRowId"].to_pylist()
    )

    # Verify no duplicate or missing source IDs.
    assert sorted(ids) == list(
        range(1, expected_rows + 1)
    )

    details = pq.read_table(
        tmp_path / f"{provider}_quarantine_details.parquet"
    )

    assert details.num_rows == 1

    assert (
        details["x_SourceRecordNumber"].to_pylist()
        == quarantined["x_SourceRowId"].to_pylist()
    )


# Tests 3 and 4: Different batch sizes
@pytest.mark.parametrize(
    "batch_size, expected_batches",
    [
        (1, 14),
        (100, 1)
    ]
)
def test_different_batch_sizes(
    batch_size,
    expected_batches,
    tmp_path
):

    report = process_billing_file(
        FIXTURES / "aws_cur_sample.csv",
        out_dir=tmp_path,
        batch_size=batch_size
    )

    assert report["batches_processed"] == expected_batches
    assert report["rows_in"] == 14
    assert report["rows_kept"] == 13
    assert report["rows_quarantined"] == 1


# Test 5: Compressed CSV processing
def test_gzip_billing_file(tmp_path):

    source = FIXTURES / "aws_cur_sample.csv"
    compressed = tmp_path / "aws_sample.csv.gz"

    with open(source, "rb") as source_file:

        with gzip.open(compressed, "wb") as target:

            shutil.copyfileobj(
                source_file,
                target
            )

    report = process_billing_file(
        compressed,
        out_dir=tmp_path / "results",
        batch_size=5
    )

    assert report["provider"] == "aws"
    assert report["rows_in"] == 14


# Test 6: Invalid batch size
def test_invalid_batch_size(tmp_path):

    with pytest.raises(ValueError, match="Batch size"):
        process_billing_file(
            FIXTURES / "aws_cur_sample.csv",
            out_dir=tmp_path,
            batch_size=0
        )


# Test 7: Missing input file
def test_missing_billing_file(tmp_path):

    with pytest.raises(FileNotFoundError):
        process_billing_file(
            tmp_path / "missing.csv",
            out_dir=tmp_path
        )


# Test 8: Unsupported billing format
def test_unsupported_billing_format(tmp_path):

    source = tmp_path / "unknown.csv"

    source.write_text(
        "name,value\nexample,100\n",
        encoding="utf-8"
    )

    with pytest.raises(ValueError):
        process_billing_file(
            source,
            out_dir=tmp_path / "results"
        )


# Test 9: Batch failure does not publish incomplete results
def test_failed_batch_cleanup(tmp_path):

    raw = pd.read_csv(
        FIXTURES / "aws_cur_sample.csv"
    )

    raw = raw.drop(
        columns=["lineItem/UsageStartDate"]
    )

    source = tmp_path / "incomplete_aws.csv"

    raw.to_csv(source, index=False)

    output = tmp_path / "results"

    with pytest.raises(ValueError):
        process_billing_file(
            source,
            out_dir=output,
            batch_size=5
        )

    assert not output.exists() or not list(output.iterdir())


# Test 10: Consistent results across batch sizes
def test_batch_results_consistent(tmp_path):

    source = FIXTURES / "aws_cur_sample.csv"

    small = tmp_path / "small_batches"
    large = tmp_path / "large_batches"

    process_billing_file(
        source,
        out_dir=small,
        batch_size=3
    )

    process_billing_file(
        source,
        out_dir=large,
        batch_size=100
    )

    small_result = pq.read_table(
        small / "aws_focus.parquet"
    )

    large_result = pq.read_table(
        large / "aws_focus.parquet"
    )

    assert (
        small_result.to_pylist()
        == large_result.to_pylist()
    )