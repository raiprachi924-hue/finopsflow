from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from src.mappings.aws import map_aws
from src.pipeline import validate_table
from src.rules import build_rules


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "aws_cur_sample.csv"
)


def sample_row():
    return pd.read_csv(
        FIXTURE,
        dtype=str,
        keep_default_na=False
    ).iloc[[0]].copy()


# Test 1, 2 and 3: Invalid billed costs
@pytest.mark.parametrize("value", ["", "invalid", "inf"])
def test_invalid_billed_cost(value):
    raw = sample_row()

    raw["lineItem/LineItemType"] = "Usage"
    raw["lineItem/UnblendedCost"] = value

    result = map_aws(raw)

    assert result["BilledCost"][0].as_py() is None
    assert result["EffectiveCost"][0].as_py() is None


# Test 4: Preserve genuine zero cost
def test_zero_cost_preserved():
    raw = sample_row()

    raw["lineItem/LineItemType"] = "Usage"
    raw["lineItem/UnblendedCost"] = "0"

    result = map_aws(raw)

    assert result["BilledCost"][0].as_py() == Decimal("0")
    assert result["EffectiveCost"][0].as_py() == Decimal("0")


# Test 5: Preserve negative credits
def test_negative_credit_preserved():
    raw = sample_row()

    raw["lineItem/LineItemType"] = "Credit"
    raw["lineItem/UnblendedCost"] = "-10.50"

    result = map_aws(raw)

    assert result["BilledCost"][0].as_py() == Decimal("-10.50")
    assert result["EffectiveCost"][0].as_py() == Decimal("-10.50")


# Test 6: Missing reservation effective cost
def test_missing_reservation_effective_cost():
    raw = sample_row()

    raw["lineItem/LineItemType"] = "DiscountedUsage"
    raw["lineItem/UnblendedCost"] = "0"
    raw["reservation/EffectiveCost"] = ""

    result = map_aws(raw)

    assert result["EffectiveCost"][0].as_py() is None


# Test 7: Missing Savings Plan effective cost
def test_missing_savings_plan_effective_cost():
    raw = sample_row()

    raw["lineItem/LineItemType"] = "SavingsPlanCoveredUsage"
    raw["savingsPlan/SavingsPlanEffectiveCost"] = ""

    result = map_aws(raw)

    assert result["EffectiveCost"][0].as_py() is None


# Test 8: Invalid billing record quarantine
def test_invalid_billed_cost_quarantine():
    raw = sample_row()

    raw["lineItem/LineItemType"] = "Usage"
    raw["lineItem/UnblendedCost"] = "invalid"

    mapped = map_aws(raw)

    kept, quarantine, counts = validate_table(
        mapped,
        build_rules(False)
    )

    assert kept.num_rows == 0
    assert quarantine.num_rows == 1
    assert quarantine["x_RejectReasons"][0].as_py()


# Test 9: Separate valid and invalid billing records
def test_invalid_and_valid_rows_separated():
    valid = sample_row()

    valid["lineItem/LineItemType"] = "Usage"
    valid["lineItem/UnblendedCost"] = "10.50"

    invalid = valid.copy()
    invalid["lineItem/UnblendedCost"] = "invalid"

    raw = pd.concat(
        [valid, invalid],
        ignore_index=True
    )

    mapped = map_aws(raw)

    kept, quarantine, counts = validate_table(
        mapped,
        build_rules(False)
    )

    assert kept.num_rows == 1
    assert quarantine.num_rows == 1
    assert kept["BilledCost"][0].as_py() == Decimal("10.50")