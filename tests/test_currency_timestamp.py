from pathlib import Path

import pandas as pd
import pytest

from src.mappings.aws import map_aws
from src.mappings.azure import map_azure
from src.mappings.common import Cols, norm
from src.pipeline import validate_table
from src.rules import build_rules


FIXTURES = Path(__file__).parent / "fixtures"


def sample_aws():
    raw = pd.read_csv(
        FIXTURES / "aws_cur_sample.csv",
        dtype=str,
        keep_default_na=False
    ).iloc[[0]].copy()

    raw.columns = [norm(col) for col in raw.columns]

    return raw


def validate(mapped):
    return validate_table(mapped, build_rules(False))


# Tests 1, 2 and 3: Valid currency codes
@pytest.mark.parametrize("currency", ["USD", "INR", "EUR"])
def test_valid_currency(currency):
    raw = sample_aws()
    raw["lineitemcurrencycode"] = currency

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert kept.num_rows == 1
    assert quarantine.num_rows == 0


# Tests 4, 5 and 6: Invalid currency codes
@pytest.mark.parametrize("currency", ["ABC", "ZZZ", "123"])
def test_invalid_currency(currency):
    raw = sample_aws()
    raw["lineitemcurrencycode"] = currency

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert kept.num_rows == 0
    assert quarantine.num_rows == 1
    assert counts["format:currency_not_iso"] == 1


# Test 7: Missing currency
def test_missing_currency():
    raw = sample_aws()
    raw["lineitemcurrencycode"] = ""

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert quarantine.num_rows == 1
    assert counts["null:BillingCurrency"] == 1


# Test 8: Azure lowercase currency standardization
def test_azure_currency_uppercase():
    raw = pd.read_csv(
        FIXTURES / "azure_cost_details_sample.csv",
        dtype=str,
        keep_default_na=False
    ).iloc[[0]].copy()

    raw.columns = [norm(col) for col in raw.columns]
    raw["billingcurrencycode"] = "usd"

    mapped = map_azure(raw)

    assert mapped["BillingCurrency"][0].as_py() == "USD"


# Test 9: Mixed ISO timestamp formats
def test_utc_timestamp_standardization():
    raw = pd.DataFrame({
        "timestamp": [
            "2024-09-01",
            "2024-09-01T00:00:00Z",
            "2024-09-01T05:30:00+05:30"
        ]
    })

    result = Cols(raw).time("timestamp")

    expected = pd.Timestamp("2024-09-01T00:00:00Z")

    assert result.notna().all()
    assert (result == expected).all()
    assert str(result.dt.tz) == "UTC"


# Test 10: Invalid timestamp
def test_invalid_timestamp():
    raw = sample_aws()
    raw["lineitemusagestartdate"] = "invalid-date"

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert quarantine.num_rows == 1
    assert counts["null:ChargePeriodStart"] == 1


# Test 11: Reversed charge period
def test_reversed_charge_period():
    raw = sample_aws()

    raw["lineitemusagestartdate"] = "2026-09-19"
    raw["lineitemusageenddate"] = "2026-09-18"

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert quarantine.num_rows == 1
    assert counts["period:charge_end_before_start"] == 1


# Test 12: Reversed billing period
def test_reversed_billing_period():
    raw = sample_aws()

    raw["billbillingperiodstartdate"] = "2026-10-01"
    raw["billbillingperiodenddate"] = "2026-09-01"

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert quarantine.num_rows == 1
    assert counts["period:billing_end_before_start"] == 1


# Test 13: Equal charge start and end
def test_equal_charge_period():
    raw = sample_aws()

    raw["lineitemusagestartdate"] = "2026-09-18"
    raw["lineitemusageenddate"] = "2026-09-18"

    mapped = map_aws(raw)
    kept, quarantine, counts = validate(mapped)

    assert quarantine.num_rows == 1
    assert counts["period:charge_end_before_start"] == 1