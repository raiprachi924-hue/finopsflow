
import pytest
from src.provider_detector import detect_provider, detect_file_provider


def test_aws_detection():
    assert detect_file_provider(
        "tests/fixtures/aws_cur_sample.csv"
    ) == "aws"


def test_azure_detection():
    assert detect_file_provider(
        "tests/fixtures/azure_cost_details_sample.csv"
    ) == "azure"


def test_azure_mca_detection():
    assert detect_file_provider(
        "tests/fixtures/azure_mca_style_sample.csv"
    ) == "azure"


def test_focus_detection():
    assert detect_file_provider(
        "data/raw/focus_sample_100000.csv.gz"
    ) == "focus"


def test_unsupported_format():
    with pytest.raises(ValueError):
        detect_provider(["Name", "Age", "Salary"])


def test_ambiguous_format():
    with pytest.raises(ValueError, match="Ambiguous"):
        detect_provider([
            "lineItem/UnblendedCost",
            "bill/PayerAccountId",
            "lineItem/LineItemType",
            "CostInBillingCurrency",
            "MeterCategory",
            "ChargeType"
        ])


def test_empty_columns():
    with pytest.raises(ValueError):
        detect_provider([])
