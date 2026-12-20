from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from src.mappings.azure import map_azure
from src.mappings.common import norm
from src.pipeline import validate_table
from src.rules import build_rules


FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "azure_cost_details_sample.csv"
)


def sample_row():
    raw = pd.read_csv(
        FIXTURE,
        dtype=str,
        keep_default_na=False
    ).iloc[[0]].copy()

    raw.columns = [norm(col) for col in raw.columns]

    raw["chargetype"] = "Usage"
    raw["pricingmodel"] = "OnDemand"

    return raw


# Tests 1, 2 and 3: Invalid cost values
@pytest.mark.parametrize("value", ["", "invalid", "inf"])
def test_invalid_azure_cost(value):
    raw = sample_row()
    raw["costinbillingcurrency"] = value

    result = map_azure(raw)

    assert result["BilledCost"][0].as_py() is None
    assert result["EffectiveCost"][0].as_py() is None


# Test 4: Genuine zero cost
def test_azure_zero_cost():
    raw = sample_row()
    raw["costinbillingcurrency"] = "0"

    result = map_azure(raw)

    assert result["BilledCost"][0].as_py() == Decimal("0")
    assert result["EffectiveCost"][0].as_py() == Decimal("0")


# Test 5: Negative refund
def test_azure_negative_refund():
    raw = sample_row()
    raw["chargetype"] = "Refund"
    raw["costinbillingcurrency"] = "-15.50"

    result = map_azure(raw)

    assert result["BilledCost"][0].as_py() == Decimal("-15.50")
    assert result["EffectiveCost"][0].as_py() == Decimal("-15.50")


# Test 6: Invalid commitment purchase
def test_invalid_commitment_purchase():
    raw = sample_row()
    raw["chargetype"] = "Purchase"
    raw["pricingmodel"] = "Reservation"
    raw["costinbillingcurrency"] = "invalid"

    result = map_azure(raw)

    assert result["BilledCost"][0].as_py() is None
    assert result["EffectiveCost"][0].as_py() is None


# Test 7: Actual commitment usage
def test_actual_reservation_usage():
    raw = sample_row()
    raw["pricingmodel"] = "Reservation"
    raw["costinbillingcurrency"] = "0"

    result = map_azure(raw, cost_basis="actual")

    assert result["BilledCost"][0].as_py() == Decimal("0")
    assert result["EffectiveCost"][0].as_py() is None


# Test 8: Actual commitment purchase
def test_actual_reservation_purchase():
    raw = sample_row()
    raw["chargetype"] = "Purchase"
    raw["pricingmodel"] = "Reservation"
    raw["costinbillingcurrency"] = "1200"

    result = map_azure(raw, cost_basis="actual")

    assert result["BilledCost"][0].as_py() == Decimal("1200")
    assert result["EffectiveCost"][0].as_py() == Decimal("0")


# Test 9: Amortized reservation usage
def test_amortized_reservation_usage():
    raw = sample_row()
    raw["pricingmodel"] = "Reservation"
    raw["costinbillingcurrency"] = "100"

    result = map_azure(raw, cost_basis="amortized")

    assert result["BilledCost"][0].as_py() is None
    assert result["EffectiveCost"][0].as_py() == Decimal("100")


# Test 10: Unused Savings Plan cost
def test_unused_savings_plan():
    raw = sample_row()
    raw["chargetype"] = "UnusedSavingsPlan"
    raw["pricingmodel"] = "SavingsPlan"
    raw["costinbillingcurrency"] = "20"

    result = map_azure(raw, cost_basis="amortized")

    assert result["BilledCost"][0].as_py() is None
    assert result["EffectiveCost"][0].as_py() == Decimal("20")
    assert (
        result["CommitmentDiscountStatus"][0].as_py()
        == "Unused"
    )


# Test 11: Unsupported cost basis
def test_unsupported_cost_basis():
    raw = sample_row()

    with pytest.raises(ValueError, match="Invalid Azure cost basis"):
        map_azure(raw, cost_basis="unknown")


# Test 12: Quarantine invalid Azure records
def test_invalid_azure_cost_quarantine():
    raw = sample_row()
    raw["costinbillingcurrency"] = "invalid"

    mapped = map_azure(raw)

    kept, quarantine, counts = validate_table(
        mapped,
        build_rules(False)
    )

    assert kept.num_rows == 0
    assert quarantine.num_rows == 1
    assert quarantine["x_RejectReasons"][0].as_py()