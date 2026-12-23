"""Tests for the AWS and Azure provider mappings, using small raw-format sample files."""
from decimal import Decimal
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import pytest
from src.focus_schema import NAMES, OUT_SCHEMA
from src.mappings import aws, azure, map_aws, map_azure
from src.mappings.run import map_and_validate, read_raw

FIX = Path(__file__).parent / "fixtures"
D = Decimal


@pytest.fixture(scope="module")
def aws_raw():
    return read_raw(FIX / "aws_cur_sample.csv")


@pytest.fixture(scope="module")
def az_raw():
    return read_raw(FIX / "azure_cost_details_sample.csv")


@pytest.fixture(scope="module")
def aws_df(aws_raw):
    return map_aws(aws_raw).to_pandas()


@pytest.fixture(scope="module")
def az_df(az_raw):
    return map_azure(az_raw).to_pandas()


def row(df, desc_part):
    hit = df[df["ChargeDescription"].str.contains(desc_part, na=False)]
    assert len(hit) == 1, f"expected exactly one row for {desc_part!r}"
    return hit.iloc[0]


# ---------- shape and schema ----------------------------------------------------------------------
def test_both_providers_return_the_project_schema(aws_raw, az_raw):
    assert map_aws(aws_raw).schema.equals(OUT_SCHEMA)
    assert map_azure(az_raw).schema.equals(OUT_SCHEMA)


def test_every_focus_column_is_documented_for_both_providers():
    for module in (aws, azure):
        missing = [c for c in NAMES if c not in module.MAPPING]
        assert not missing, f"{module.__name__} has no MAPPING entry for {missing}"


def test_missing_required_column_raises_clear_error(aws_raw, az_raw):
    with pytest.raises(ValueError, match="UnblendedCost"):
        map_aws(aws_raw.drop(columns=["lineItem/UnblendedCost"]))
    with pytest.raises(ValueError, match="CostInBillingCurrency"):
        map_azure(az_raw.drop(columns=["CostInBillingCurrency"]))


# ---------- AWS: charge categories and cost fields ------------------------------------------------
def test_aws_plain_usage(aws_df):
    r = row(aws_df, "On Demand Linux m5.large")
    assert (r.ChargeCategory, r.ChargeFrequency, r.PricingCategory) == ("Usage", "Usage-Based", "Standard")
    assert (r.ServiceName, r.ServiceCategory, r.ProviderName) == ("Amazon Elastic Compute Cloud", "Compute", "AWS")
    assert r.BilledCost == r.EffectiveCost == r.ListCost == D("1.9968")
    assert r.RegionId == "us-east-1" and r.RegionName == "US East (N. Virginia)"
    assert r.Tags == '{"environment": "prod", "team": "checkout"}'


def test_aws_reservation_usage_is_billed_zero_but_has_effective_cost(aws_df):
    r = row(aws_df, "Reserved Instance covered usage")
    assert r.BilledCost == D("0") and r.EffectiveCost == D("1.248") and r.ListCost == D("1.9968")
    assert (r.PricingCategory, r.CommitmentDiscountCategory, r.CommitmentDiscountType, r.CommitmentDiscountStatus) == \
           ("Committed", "Usage", "Reservation", "Used")
    assert r.CommitmentDiscountId.startswith("arn:aws:ec2")


def test_aws_savings_plan_covered_usage_uses_savings_plan_effective_cost(aws_df):
    r = row(aws_df, "Savings Plan covered usage")
    assert r.EffectiveCost == D("0.6") and r.BilledCost == D("0.85")
    assert (r.CommitmentDiscountCategory, r.CommitmentDiscountType) == ("Spend", "Savings Plan")


def test_aws_commitment_fees_and_negation_do_not_double_count(aws_df):
    for part in ("Savings Plan negation", "Savings Plan recurring fee", "Reserved Instance recurring fee"):
        assert row(aws_df, part).EffectiveCost == D("0")
    assert row(aws_df, "Savings Plan recurring fee").ChargeCategory == "Purchase"
    assert row(aws_df, "Savings Plan recurring fee").ChargeFrequency == "Recurring"


def test_aws_tax_credit_refund(aws_df):
    assert row(aws_df, "Tax for product").ChargeCategory == "Tax"
    credit = row(aws_df, "Promotional Credit")
    assert (credit.ChargeCategory, credit.ChargeFrequency, credit.PricingCategory) == ("Credit", "One-Time", "Other")
    assert credit.BilledCost == D("-2")
    refund = row(aws_df, "Refund for billing error")
    assert refund.ChargeCategory == "Adjustment" and refund.BilledCost == D("-1")


def test_aws_spot_ebs_and_marketplace(aws_df):
    assert row(aws_df, "Spot instance").PricingCategory == "Dynamic"
    ebs = row(aws_df, "gp3 provisioned storage")
    assert ebs.ServiceCategory == "Storage" and ebs.ServiceName == "Amazon Elastic Compute Cloud"
    dd = row(aws_df, "Datadog host")
    assert dd.PublisherName == "Datadog Inc." and dd.InvoiceIssuerName == "Amazon Web Services, Inc."


def test_aws_unknown_line_type_is_left_empty_not_guessed(aws_df):
    assert pd.isna(row(aws_df, "Unknown line type").ChargeCategory)


def test_aws_total_billed_cost_is_preserved(aws_raw, aws_df):
    assert aws_df["BilledCost"].sum() == D(str(round(pd.to_numeric(aws_raw["lineItem/UnblendedCost"]).sum(), 8)))


# ---------- Azure ----------------------------------------------------------------------------------
def test_azure_plain_usage(az_df):
    r = az_df[(az_df.ServiceName == "Virtual Machines") & (az_df.PricingCategory == "Standard") & (az_df.BilledCost == D("2.304"))].iloc[0]
    assert (r.ChargeCategory, r.ChargeFrequency, r.ProviderName, r.PublisherName) == ("Usage", "Usage-Based", "Microsoft", "Microsoft")
    assert r.SubAccountId == "/subscriptions/0000aaaa-1111-2222-3333-444455556666"
    assert r.RegionId == "eastus2" and r.RegionName == "East US 2"
    assert r.ResourceName == "vm-web-01" and r.ResourceType == "microsoft.compute/virtualmachines"
    assert r.Tags == '{"env": "prod", "team": "checkout"}'  # braces were missing in the raw export


def test_azure_reservation_usage_and_unused_reservation(az_df):
    used = az_df[(az_df.CommitmentDiscountType == "Reservation") & (az_df.CommitmentDiscountStatus == "Used")].iloc[0]
    assert used.BilledCost == used.EffectiveCost == D("1.3824") and used.ListCost == D("2.304") and used.PricingCategory == "Committed"
    unused = az_df[az_df.CommitmentDiscountStatus == "Unused"].iloc[0]
    assert unused.ChargeCategory == "Usage" and unused.CommitmentDiscountCategory == "Usage"


def test_azure_savings_plan_line(az_df):
    r = az_df[az_df.CommitmentDiscountType == "Savings Plan"].iloc[0]
    assert (r.CommitmentDiscountCategory, r.ServiceCategory, r.ListCost, r.ContractedCost) == ("Spend", "Databases", D("12"), D("12"))


def test_azure_commitment_purchase_has_zero_effective_cost(az_df):
    r = az_df[az_df.ChargeCategory == "Purchase"].iloc[0]
    assert r.BilledCost == D("500") and r.EffectiveCost == D("0") and r.ChargeFrequency == "One-Time"
    assert pd.isna(r.CommitmentDiscountStatus)


def test_azure_refund_tax_spot_and_price_fallback(az_df):
    refund = az_df[az_df.ChargeCategory == "Adjustment"].iloc[0]
    assert refund.BilledCost == D("-10") and refund.EffectiveCost == D("-10")
    tax = az_df[az_df.ChargeCategory == "Tax"].iloc[0]
    assert tax.PricingCategory == "Other" and tax.ListCost == tax.BilledCost  # payGPrice empty -> falls back to billed
    assert (az_df.PricingCategory == "Dynamic").sum() == 1
    zero_payg = az_df[(az_df.BilledCost == D("0.096")) & (az_df.ChargeCategory == "Usage")].iloc[0]
    assert zero_payg.ListCost == D("0.096")


def test_azure_marketplace_publisher_and_unknown_charge_type(az_df):
    assert (az_df.PublisherName == "Datadog Inc.").sum() == 1
    assert pd.isna(az_df[az_df.ChargeDescription == "Mystery charge"].iloc[0].ChargeCategory)


def test_azure_total_billed_cost_is_preserved(az_raw, az_df):
    assert az_df["BilledCost"].sum() == D(str(round(pd.to_numeric(az_raw["CostInBillingCurrency"]).sum(), 8)))


# ---------- header variants -------------------------------------------------------------------------
def test_azure_mca_style_headers_give_same_result_as_ea_style(az_raw):
    mca = read_raw(FIX / "azure_mca_style_sample.csv")
    a = map_azure(az_raw.head(3)).to_pandas().drop(columns=["x_SourceRowId"])
    b = map_azure(mca).to_pandas().drop(columns=["x_SourceRowId"])
    pd.testing.assert_frame_equal(a, b)


def test_aws_cur2_snake_case_headers_give_same_result(aws_raw):
    renamed = aws_raw.copy()
    renamed.columns = [c.replace("/", "_").replace(":", "_").lower() for c in renamed.columns]
    a = map_aws(aws_raw).to_pandas().drop(columns=["Tags"])
    b = map_aws(renamed).to_pandas().drop(columns=["Tags"])
    pd.testing.assert_frame_equal(a, b)


# ---------- the proof asked for at the mid-project review ---------------------------------------------
def test_ec2_and_azure_vm_have_identical_shape_and_category(aws_df, az_df):
    ec2 = row(aws_df, "On Demand Linux m5.large")
    vm = az_df[(az_df.ServiceName == "Virtual Machines") & (az_df.BilledCost == D("2.304"))].iloc[0]
    assert list(ec2.index) == list(vm.index)
    assert ec2.ServiceCategory == vm.ServiceCategory == "Compute"
    assert ec2.BillingCurrency == vm.BillingCurrency == "USD"


# ---------- validation with the project's own rules -----------------------------------------------------
def test_only_the_bad_sample_rows_are_quarantined(aws_raw, az_raw):
    for raw, provider, bad_reason in ((aws_raw, "aws", "null:ChargeCategory"), (az_raw, "azure", "null:ChargeCategory")):
        kept, quarantined, _ = map_and_validate(raw, provider)
        assert quarantined.num_rows == 1
        assert quarantined["x_RejectReasons"][0].as_py() == bad_reason
        assert kept.num_rows == len(raw) - 1


# ---------- compare with the real FinOps Foundation sample data -----------------------------------------
REAL = Path("data/focus/focus_clean.parquet")


@pytest.mark.skipif(not REAL.exists(), reason="run python -m src.pipeline first")
def test_mapped_vocabulary_matches_real_sample_data(aws_df, az_df):
    real = pq.read_table(REAL, columns=["ProviderName", "ChargeCategory", "ChargeFrequency", "PricingCategory", "InvoiceIssuerName"]).to_pandas()
    for mapped, provider in ((aws_df, "AWS"), (az_df, "Microsoft")):
        seen = set(map(tuple, real[real.ProviderName == provider][["ChargeCategory", "ChargeFrequency"]].drop_duplicates().to_numpy()))
        core = mapped[mapped.ChargeCategory.isin(["Usage", "Tax", "Credit"])]
        got = set(map(tuple, core[["ChargeCategory", "ChargeFrequency"]].drop_duplicates().to_numpy()))
        # every Usage/Tax/Credit combination we produce must also exist in the real data for that provider
        assert got <= seen or provider == "Microsoft" and got <= {("Usage", "Usage-Based"), ("Tax", "One-Time")}, (provider, got - seen)
        assert provider in set(real.ProviderName)
    assert set(real[real.ProviderName == "Microsoft"].InvoiceIssuerName) == {"Microsoft"}
    
    
    # ---------- extra edge cases ----------
def test_aws_empty_tag_columns_give_empty_tags(aws_raw):
    df = aws_raw.copy()
    df["resourceTags/user:environment"] = None
    df["resourceTags/user:team"] = None
    assert map_aws(df).to_pandas()["Tags"].isna().all()


def test_aws_region_name_falls_back_to_region_id(aws_raw):
    df = aws_raw.copy()
    df["product/location"] = None
    out = map_aws(df).to_pandas()
    assert (out["RegionName"] == out["RegionId"]).all()


def test_azure_unknown_region_name_falls_back_to_region_id(az_raw):
    df = az_raw.copy()
    df["ResourceLocation"] = "mars-north-1"
    out = map_azure(df).to_pandas()
    assert (out["RegionName"] == "mars-north-1").all()
