from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.mappings.run import (
    read_raw,
    map_and_validate
)
from src.reconciliation import (
    reconcile,
    source_costs
)
from src.unified_pipeline import run_unified


FIXTURES = Path(__file__).parent / "fixtures"

AWS_FILE = FIXTURES / "aws_cur_sample.csv"
AZURE_FILE = FIXTURES / "azure_cost_details_sample.csv"


# Test 1: AWS source cost extraction
def test_aws_source_costs():

    row = {
        "lineItem/LineItemType": "Usage",
        "lineItem/UnblendedCost": "10.50"
    }

    billed, effective = source_costs(
        row,
        "aws",
        "legacy"
    )

    assert billed == Decimal("10.50")
    assert effective == Decimal("10.50")


# Test 2: Unused reservation cost
def test_unused_reservation_cost():

    row = {
        "lineItem/LineItemType": "RIFee",
        "lineItem/UnblendedCost": "20",
        "reservation/UnusedAmortizedUpfrontFeeForBillingPeriod": "3",
        "reservation/UnusedRecurringFee": "2"
    }

    billed, effective = source_costs(
        row,
        "aws",
        "legacy"
    )

    assert billed == Decimal("20")
    assert effective == Decimal("5")


# Test 3: Unused Savings Plan cost
def test_unused_savings_plan_cost():

    row = {
        "lineItem/LineItemType": "SavingsPlanRecurringFee",
        "lineItem/UnblendedCost": "10",
        "savingsPlan/TotalCommitmentToDate": "10",
        "savingsPlan/UsedCommitment": "7"
    }

    billed, effective = source_costs(
        row,
        "aws",
        "legacy"
    )

    assert billed == Decimal("10")
    assert effective == Decimal("3")


# Test 4: Unknown Azure commitment cost basis
def test_unknown_azure_commitment_basis():

    row = {
        "pricingModel": "Reservation",
        "chargeType": "Usage",
        "costInBillingCurrency": "100"
    }

    billed, effective = source_costs(
        row,
        "azure",
        "legacy"
    )

    assert billed is None
    assert effective is None


# Test 5: Strict mode quarantines unresolved AWS commitment costs
def test_strict_commitment_protection():

    raw = read_raw(AWS_FILE).iloc[[0]].copy()

    raw["lineItem/LineItemType"] = "RIFee"

    raw[
        "reservation/UnusedAmortizedUpfrontFeeForBillingPeriod"
    ] = "3"

    raw["reservation/UnusedRecurringFee"] = "2"

    kept, quarantined, counts = map_and_validate(
        raw,
        "aws",
        strict_focus=True
    )

    assert quarantined.num_rows == 1
    assert counts["null:EffectiveCost"] == 1


# Test 6: Reconcile AWS and Azure billing records
def test_financial_reconciliation(tmp_path):

    run_unified(
        [AWS_FILE, AZURE_FILE],
        out_dir=tmp_path,
        batch_size=5
    )

    report = reconcile(
        [AWS_FILE, AZURE_FILE],
        tmp_path,
        batch_size=5
    )

    assert report["rows_reconciled"] == 27

    aws_billed = next(
        group
        for group in report["groups"]
        if group["provider"] == "AWS"
        and group["metric"] == "BilledCost"
    )

    assert aws_billed["status"] == "matched"

    assert aws_billed["compared_difference"] == Decimal("0")

    assert report["full_financial_match"] is False

    assert (
        tmp_path / "cost_reconciliation.json"
    ).exists()


# Test 7: Detect modified financial amounts
def test_cost_mismatch_detection(tmp_path):

    run_unified(
        [AWS_FILE],
        out_dir=tmp_path,
        batch_size=5
    )

    path = tmp_path / "unified_focus.parquet"

    table = pq.read_table(path)

    index = table.schema.get_field_index(
        "BilledCost"
    )

    field = table.schema.field(index)

    values = table["BilledCost"].to_pylist()

    values[0] += Decimal("1.00")

    table = table.set_column(
        index,
        field,
        pa.array(values, type=field.type)
    )

    pq.write_table(table, path)

    report = reconcile(
        [AWS_FILE],
        tmp_path,
        batch_size=5
    )

    billed = next(
        group
        for group in report["groups"]
        if group["metric"] == "BilledCost"
    )

    assert billed["status"] == "mismatch"

    assert billed["mismatched_rows"] == 1

    assert billed["compared_difference"] == Decimal("-1.00")


# Test 8: Detect incorrectly changed currency
def test_currency_mismatch_detection(tmp_path):

    run_unified(
        [AWS_FILE],
        out_dir=tmp_path
    )

    path = tmp_path / "unified_focus.parquet"

    table = pq.read_table(path)

    index = table.schema.get_field_index(
        "BillingCurrency"
    )

    values = table["BillingCurrency"].to_pylist()

    values[0] = "EUR"

    table = table.set_column(
        index,
        "BillingCurrency",
        pa.array(values, type=pa.string())
    )

    pq.write_table(table, path)

    with pytest.raises(
        ValueError,
        match="Provider or currency mismatch"
    ):

        reconcile(
            [AWS_FILE],
            tmp_path
        )


# Test 9: Detect duplicate row IDs
def test_duplicate_row_id_detection(tmp_path):

    run_unified(
        [AWS_FILE],
        out_dir=tmp_path
    )

    path = tmp_path / "unified_focus.parquet"

    table = pq.read_table(path)

    index = table.schema.get_field_index(
        "x_SourceRowId"
    )

    values = table["x_SourceRowId"].to_pylist()

    values[1] = values[0]

    table = table.set_column(
        index,
        "x_SourceRowId",
        pa.array(values, type=pa.int64())
    )

    pq.write_table(table, path)

    with pytest.raises(
        ValueError,
        match="Missing or duplicate unified row IDs"
    ):

        reconcile(
            [AWS_FILE],
            tmp_path
        )


# Test 10: Keep different currencies separate
def test_multiple_currency_reconciliation(tmp_path):

    raw = read_raw(AWS_FILE).iloc[[0, 0]].copy()

    raw["lineItem/CurrencyCode"] = [
        "USD",
        "EUR"
    ]

    source = tmp_path / "aws_multi_currency.csv"

    raw.to_csv(
        source,
        index=False
    )

    results = tmp_path / "results"

    run_unified(
        [source],
        out_dir=results
    )

    report = reconcile(
        [source],
        results
    )

    groups = [
        group
        for group in report["groups"]
        if group["metric"] == "BilledCost"
    ]

    assert {
        group["currency"]
        for group in groups
    } == {"USD", "EUR"}

    assert all(
        group["status"] == "matched"
        for group in groups
    )