from pathlib import Path

import pandas as pd
import pyarrow as pa
import pytest

from src.mappings.aws import map_aws
from src.pipeline import validate_table
from src.rules import build_rules


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "aws_cur_sample.csv"
)


def sample_table():
    raw = pd.read_csv(
        FIXTURE,
        dtype=str,
        keep_default_na=False
    ).iloc[[0]].copy()

    return map_aws(raw)


def change_columns(table, changes):
    """Change selected fields without altering the Arrow schema."""

    for name, value in changes.items():
        index = table.schema.get_field_index(name)
        field = table.schema.field(index)

        table = table.set_column(
            index,
            field,
            pa.array([value], type=field.type)
        )

    return table


# Tests 1-14: Check all new conditional rules
@pytest.mark.parametrize(
    "changes, rule_id",
    [
        (
            {"ConsumedQuantity": None},
            "strict:usage_missing_ConsumedQuantity"
        ),
        (
            {"ConsumedUnit": None},
            "strict:usage_missing_ConsumedUnit"
        ),
        (
            {"ChargeCategory": "Credit"},
            "strict:nonusage_has_ConsumedQuantity"
        ),
        (
            {"ChargeCategory": "Credit"},
            "strict:nonusage_has_ConsumedUnit"
        ),
        (
            {"PricingQuantity": None},
            "strict:pricing_missing_PricingQuantity"
        ),
        (
            {"PricingUnit": None},
            "strict:pricing_missing_PricingUnit"
        ),
        (
            {"ChargeCategory": "Tax"},
            "strict:tax_has_PricingQuantity"
        ),
        (
            {"ChargeCategory": "Tax"},
            "strict:tax_has_PricingUnit"
        ),
        (
            {
                "CommitmentDiscountId": "test-reservation",
                "CommitmentDiscountCategory": None
            },
            "strict:commitment_missing_CommitmentDiscountCategory"
        ),
        (
            {
                "CommitmentDiscountId": "test-reservation",
                "CommitmentDiscountType": None
            },
            "strict:commitment_missing_CommitmentDiscountType"
        ),
        (
            {"CommitmentDiscountCategory": "Usage"},
            "strict:commitment_without_id_CommitmentDiscountCategory"
        ),
        (
            {"CommitmentDiscountType": "Reservation"},
            "strict:commitment_without_id_CommitmentDiscountType"
        ),
        (
            {"CommitmentDiscountStatus": "Used"},
            "strict:commitment_without_id_CommitmentDiscountStatus"
        ),
        (
            {
                "CommitmentDiscountId": "test-reservation",
                "CommitmentDiscountStatus": None
            },
            "strict:commitment_usage_missing_status"
        ),
    ]
)
def test_strict_conditional_rules(changes, rule_id):
    table = change_columns(sample_table(), changes)

    kept, quarantine, counts = validate_table(
        table,
        build_rules(strict_focus=True),
        strict_schema=True
    )

    assert kept.num_rows == 0
    assert quarantine.num_rows == 1
    assert counts[rule_id] == 1
    assert rule_id in quarantine["x_RejectReasons"][0].as_py()


# Test 15: Valid record passes strict validation
def test_valid_record_strict_mode():
    table = sample_table()

    kept, quarantine, counts = validate_table(
        table,
        build_rules(strict_focus=True),
        strict_schema=True
    )

    assert kept.num_rows == 1
    assert quarantine.num_rows == 0


# Test 16: Missing required schema column
def test_missing_schema_column():
    table = sample_table().drop(["BillingCurrency"])

    with pytest.raises(ValueError, match="Invalid FOCUS Arrow schema"):
        validate_table(
            table,
            build_rules(strict_focus=True),
            strict_schema=True
        )


# Test 17: Incorrect column data type
def test_invalid_schema_data_type():
    table = sample_table()

    index = table.schema.get_field_index("BillingCurrency")

    table = table.set_column(
        index,
        "BillingCurrency",
        pa.array([123], type=pa.int64())
    )

    with pytest.raises(ValueError, match="Invalid FOCUS Arrow schema"):
        validate_table(
            table,
            build_rules(strict_focus=True),
            strict_schema=True
        )


# Test 18: Contradictory validation modes
def test_incompatible_validation_modes():
    with pytest.raises(ValueError):
        build_rules(
            lenient=True,
            strict_focus=True
        )


# Test 19: Existing normal mode remains compatible
def test_normal_mode_compatibility():
    table = change_columns(
        sample_table(),
        {"ConsumedQuantity": None}
    )

    kept, quarantine, counts = validate_table(
        table,
        build_rules()
    )

    assert kept.num_rows == 1
    assert quarantine.num_rows == 0