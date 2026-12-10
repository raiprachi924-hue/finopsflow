import csv, gzip
from pathlib import Path
import pyarrow.parquet as pq
import pytest
from src.focus_schema import NAMES, OUT_SCHEMA
from src.pipeline import run

BASE = {
    "AvailabilityZone": None, "BilledCost": "1.50000000000", "BillingAccountId": "123456789012",
    "BillingAccountName": "Acme", "BillingCurrency": "USD", "BillingPeriodEnd": "2024-10-01 00:00:00",
    "BillingPeriodStart": "2024-09-01 00:00:00", "ChargeCategory": "Usage", "ChargeClass": None,
    "ChargeDescription": "compute hours", "ChargeFrequency": "Usage-Based",
    "ChargePeriodEnd": "2024-09-18 23:00:00", "ChargePeriodStart": "2024-09-18 22:00:00",
    "ConsumedQuantity": "2.000000000000000", "ConsumedUnit": "Hours", "ContractedCost": "1.50000000000",
    "EffectiveCost": "1.50000000000", "InvoiceIssuerName": "Amazon Web Services, Inc.",
    "ListCost": "2.00000000000", "ListUnitPrice": "1.00000000000000000", "PricingCategory": "Standard",
    "PricingQuantity": "2.00000000000", "PricingUnit": "Hours", "ProviderName": "AWS",
    "PublisherName": "Amazon Web Services, Inc.", "RegionId": "us-east-1", "RegionName": "US East",
    "ResourceId": "i-1", "ServiceCategory": "Compute", "Id": "1", "ServiceName": "Amazon EC2",
    "SkuId": "S1", "SubAccountId": "42", "SubAccountName": "dev", "Tags": '{"environment": "prod"}',
}
HEADER = list(BASE)


def write_csv(path, variants):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(HEADER)
        for i, v in enumerate(variants):
            row = {**BASE, "Id": str(i), **v}
            w.writerow(["NULL" if row[h] is None else row[h] for h in HEADER])


def go(tmp_path, variants, **kw):
    src = tmp_path / "in.csv"
    write_csv(src, variants)
    rep = run(src, tmp_path / "out", tmp_path / "rep", **kw)
    good = pq.read_table(tmp_path / "out" / "focus_clean.parquet")
    bad = pq.read_table(tmp_path / "out" / "focus_quarantine.parquet")
    return rep, good, bad


def test_clean_row_passes_with_exact_schema(tmp_path):
    rep, good, bad = go(tmp_path, [{}])
    assert good.num_rows == 1 and bad.num_rows == 0
    assert good.schema.equals(OUT_SCHEMA)


def test_spelling_variants_are_fixed(tmp_path):
    rep, good, _ = go(tmp_path, [{"ChargeCategory": "usage", "ChargeFrequency": "Usage-based",
                                  "PricingCategory": "standard", "ServiceCategory": "Others"}])
    r = good.to_pylist()[0]
    assert (r["ChargeCategory"], r["ChargeFrequency"], r["PricingCategory"], r["ServiceCategory"]) == \
           ("Usage", "Usage-Based", "Standard", "Other")
    assert rep["auto_fixes"]["standardized_spelling:ChargeCategory"] == 1


def test_missing_mandatory_value_is_quarantined(tmp_path):
    rep, good, bad = go(tmp_path, [{}, {"ContractedCost": None}, {"BillingCurrency": None}])
    assert good.num_rows == 1 and bad.num_rows == 2
    reasons = " ".join(bad["x_RejectReasons"].to_pylist())
    assert "null:ContractedCost" in reasons and "null:BillingCurrency" in reasons


def test_unknown_service_category_is_quarantined_not_guessed(tmp_path):
    _, good, bad = go(tmp_path, [{"ServiceCategory": "GCP"}])
    assert good.num_rows == 0 and "enum:ServiceCategory" in bad["x_RejectReasons"][0].as_py()


def test_lenient_mode_keeps_row_and_flags_it(tmp_path):
    _, good, bad = go(tmp_path, [{"ContractedCost": None}], lenient=True)
    assert good.num_rows == 1 and bad.num_rows == 0
    assert "null:ContractedCost" in good["x_QualityFlags"][0].as_py()


def test_bad_period_is_quarantined(tmp_path):
    _, good, bad = go(tmp_path, [{"ChargePeriodEnd": "2024-09-18 21:00:00"}])
    assert bad.num_rows == 1 and "period:charge_end_before_start" in bad["x_RejectReasons"][0].as_py()


def test_money_keeps_exact_decimals(tmp_path):
    _, good, _ = go(tmp_path, [{"BilledCost": "0.00000080000"}])
    assert str(good["BilledCost"][0].as_py()) == "8.0000E-7" or float(good["BilledCost"][0].as_py()) == 8e-7


def test_row_counts_always_add_up(tmp_path):
    rep, good, bad = go(tmp_path, [{}, {"ListCost": None}, {"ChargeCategory": "tax"}, {"ServiceCategory": "Nope"}])
    assert rep["summary"]["rows_in"] == good.num_rows + bad.num_rows == 4


REAL = Path("data/raw/focus_sample.csv")


@pytest.mark.skipif(not REAL.exists(), reason="real sample not downloaded")
def test_real_1000_row_sample(tmp_path):
    rep = run(REAL, tmp_path / "o", tmp_path / "r")
    s = rep["summary"]
    assert s["rows_in"] == 1000 and s["rows_kept"] + s["rows_quarantined"] == 1000
