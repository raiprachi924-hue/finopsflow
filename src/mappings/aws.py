"""AWS Cost and Usage Report (CUR) -> FOCUS 1.0.

Works with legacy CUR names (lineItem/UnblendedCost) and CUR 2.0 names (line_item_unblended_cost).
Run `python -m src.mappings.docs` to regenerate docs/aws_mapping.md from MAPPING below.
"""
import json
import numpy as np
import pandas as pd
from .common import Cols, norm, isin, lookup, finalize

PROVIDER = "AWS"

REQUIRED = ["lineItem/LineItemType", "lineItem/UsageStartDate", "lineItem/UsageEndDate",
            "lineItem/UnblendedCost", "lineItem/ProductCode", "lineItem/UsageAccountId",
            "lineItem/CurrencyCode", "bill/PayerAccountId",
            "bill/BillingPeriodStartDate", "bill/BillingPeriodEndDate"]

# ---- line-type groups -------------------------------------------------------------------------
USAGE_LIKE = ["Usage", "DiscountedUsage", "SavingsPlanCoveredUsage", "SavingsPlanNegation"]
CATEGORY = {
    "Usage": "Usage", "DiscountedUsage": "Usage", "SavingsPlanCoveredUsage": "Usage",
    "SavingsPlanNegation": "Usage",
    "Fee": "Purchase", "RIFee": "Purchase", "SavingsPlanRecurringFee": "Purchase",
    "SavingsPlanUpfrontFee": "Purchase",
    "Tax": "Tax", "Credit": "Credit", "EdpDiscount": "Credit", "PrivateRateDiscount": "Credit",
    "BundledDiscount": "Credit", "Refund": "Adjustment",
}
FREQUENCY = {  # matches what the real FOCUS sample shows for AWS
    "Usage": "Usage-Based", "DiscountedUsage": "Usage-Based", "SavingsPlanCoveredUsage": "Usage-Based",
    "SavingsPlanNegation": "Usage-Based", "Tax": "Usage-Based",
    "Fee": "Recurring", "RIFee": "Recurring", "SavingsPlanRecurringFee": "Recurring",
    "SavingsPlanUpfrontFee": "One-Time",
    "Credit": "One-Time", "EdpDiscount": "One-Time", "PrivateRateDiscount": "One-Time",
    "BundledDiscount": "One-Time", "Refund": "One-Time",
}
RESERVATION_LINES = ["DiscountedUsage", "RIFee"]
SAVINGS_PLAN_LINES = ["SavingsPlanCoveredUsage", "SavingsPlanNegation",
                      "SavingsPlanRecurringFee", "SavingsPlanUpfrontFee"]
COMMITTED_LINES = RESERVATION_LINES + SAVINGS_PLAN_LINES

_SERVICE_CATEGORY = {
    "Amazon Elastic Compute Cloud": "Compute", "AmazonEC2": "Compute",
    "AWS Lambda": "Compute", "AWSLambda": "Compute",
    "Amazon Simple Storage Service": "Storage", "AmazonS3": "Storage",
    "Amazon Relational Database Service": "Databases", "AmazonRDS": "Databases",
    "Amazon DynamoDB": "Databases", "AmazonDynamoDB": "Databases",
    "Amazon Virtual Private Cloud": "Networking", "AmazonVPC": "Networking",
    "Elastic Load Balancing": "Networking", "AWSELB": "Networking",
    "Amazon CloudFront": "Networking", "AmazonCloudFront": "Networking",
    "AmazonCloudWatch": "Management and Governance", "AWS CloudTrail": "Management and Governance",
    "AWSCloudTrail": "Management and Governance", "AWS Systems Manager": "Management and Governance",
    "Amazon Simple Queue Service": "Integration", "AWSQueueService": "Integration",
}
SERVICE_CATEGORY = {norm(k): v for k, v in _SERVICE_CATEGORY.items()}

# ---- documentation table (used by docs.py and checked by tests) -----------------------------------
MAPPING = {
    "x_SourceRowId": ("(row number)", "Position of the row in the input file"),
    "AvailabilityZone": ("lineItem/AvailabilityZone", "Copy"),
    "BilledCost": ("lineItem/UnblendedCost", "The amount on the invoice line (0 for reservation-covered usage)"),
    "BillingAccountId": ("bill/PayerAccountId", "Copy as text"),
    "BillingAccountName": ("bill/PayerAccountName", "Copy if the column exists, otherwise empty"),
    "BillingCurrency": ("lineItem/CurrencyCode", "Copy (3-letter code)"),
    "BillingPeriodEnd": ("bill/BillingPeriodEndDate", "Parse as UTC timestamp"),
    "BillingPeriodStart": ("bill/BillingPeriodStartDate", "Parse as UTC timestamp"),
    "ChargeCategory": ("lineItem/LineItemType", "Usage/DiscountedUsage/SavingsPlanCoveredUsage/SavingsPlanNegation -> Usage; "
                       "Fee/RIFee/SavingsPlan fees -> Purchase; Tax -> Tax; Credit/discounts -> Credit; Refund -> Adjustment; "
                       "anything else stays empty (row is quarantined, never guessed)"),
    "ChargeClass": ("-", "Not mapped (empty)"),
    "ChargeDescription": ("lineItem/LineItemDescription", "Copy"),
    "ChargeFrequency": ("lineItem/LineItemType", "Usage and Tax -> Usage-Based; Fee/RIFee/SP recurring fee -> Recurring; "
                        "SP upfront fee, Credit, Refund -> One-Time"),
    "ChargePeriodEnd": ("lineItem/UsageEndDate", "Parse as UTC timestamp"),
    "ChargePeriodStart": ("lineItem/UsageStartDate", "Parse as UTC timestamp"),
    "CommitmentDiscountCategory": ("LineItemType", "Reservation lines -> Usage; Savings Plan lines -> Spend"),
    "CommitmentDiscountId": ("reservation/ReservationARN or savingsPlan/SavingsPlanARN", "Copy the matching ARN"),
    "CommitmentDiscountName": ("-", "Not mapped (empty)"),
    "CommitmentDiscountStatus": ("LineItemType", "DiscountedUsage / SavingsPlanCoveredUsage -> Used; otherwise empty"),
    "CommitmentDiscountType": ("LineItemType", "Reservation lines -> Reservation; Savings Plan lines -> Savings Plan"),
    "ConsumedQuantity": ("lineItem/UsageAmount", "Copy as number"),
    "ConsumedUnit": ("pricing/unit", "Copy"),
    "ContractedCost": ("lineItem/UnblendedRate x lineItem/UsageAmount", "Usage, DiscountedUsage and SavingsPlanCoveredUsage lines with a rate > 0: rate x amount; SavingsPlanNegation: same as BilledCost; all other lines: same as EffectiveCost"),
    "ContractedUnitPrice": ("lineItem/UnblendedRate", "Copy as number"),
    "EffectiveCost": ("depends on line type", "Usage -> UnblendedCost; DiscountedUsage -> reservation/EffectiveCost; "
                      "SavingsPlanCoveredUsage -> savingsPlan/SavingsPlanEffectiveCost; Negation, RIFee and Savings Plan fees -> 0 "
                      "(their cost is already inside the amortized usage lines); everything else -> UnblendedCost"),
    "InvoiceIssuerName": ("bill/InvoicingEntity", "Copy; default 'Amazon Web Services, Inc.' if the column is missing"),
    "ListCost": ("pricing/publicOnDemandCost", "Copy; if empty use BilledCost"),
    "ListUnitPrice": ("pricing/publicOnDemandRate", "Copy as number"),
    "PricingCategory": ("LineItemType + lineItem/UsageType", "UsageType contains 'SpotUsage' -> Dynamic; commitment lines -> Committed; "
                        "Usage and Fee -> Standard; Tax, Credit, Refund -> Other"),
    "PricingQuantity": ("lineItem/UsageAmount", "Copy as number"),
    "PricingUnit": ("pricing/unit", "Copy"),
    "ProviderName": ("-", "Fixed value 'AWS'"),
    "PublisherName": ("lineItem/LegalEntity", "Copy (shows the Marketplace seller, e.g. Datadog Inc.); default 'Amazon Web Services, Inc.'"),
    "RegionId": ("product/region", "Copy"),
    "RegionName": ("product/location", "Copy; if empty use the region id"),
    "ResourceId": ("lineItem/ResourceId", "Copy"),
    "ResourceName": ("-", "Not mapped (empty)"),
    "ResourceType": ("-", "Not mapped (empty)"),
    "ServiceCategory": ("product/ProductName (or lineItem/ProductCode)", "Lookup table; UsageType containing 'EBS:' -> Storage; unknown service -> Other"),
    "ServiceName": ("product/ProductName", "Copy; if empty use lineItem/ProductCode"),
    "SkuId": ("product/sku", "Copy"),
    "SkuPriceId": ("product/sku + pricing/RateCode", "'sku.RateCode' when both exist, otherwise empty"),
    "SubAccountId": ("lineItem/UsageAccountId", "Copy as text"),
    "SubAccountName": ("lineItem/UsageAccountName", "Copy if the column exists, otherwise empty"),
    "Tags": ("resourceTags/user:* columns (or resource_tags)", "Combine into one JSON object, skipping empty tags"),
}
COST_NOTES = """\
- **BilledCost** is what AWS invoices. Reservation-covered usage is billed at 0.
- **EffectiveCost** is the amortized cost. For reservation and Savings Plan usage it comes from the discount columns, not from UnblendedCost.
  Commitment purchase lines (RIFee, Savings Plan fees) and negation lines get 0, because their cost is already spread over the usage they cover. Counting both would double the spend.
- **ListCost** is the public on-demand price (`pricing/publicOnDemandCost`), and **ContractedCost** is the negotiated rate times the quantity, before commitment discounts.
- Credits, refunds and taxes are separate charge categories. Their costs keep the sign given by AWS (credits and refunds are negative).
"""
ASSUMPTIONS = """\
- Which `LineItemType` values count as Credit versus Adjustment (EdpDiscount, PrivateRateDiscount, BundledDiscount, Refund).
- The unused part of a reservation (RIFee) and Savings Plan commitment: this mapping gives them EffectiveCost 0 (a simplification).
- ContractedCost for commitment-covered usage uses UnblendedRate x UsageAmount; check this against the FOCUS spec definition.
- SkuPriceId is only an approximation of the three-part id used in the FinOps Foundation sample data.
"""


def _tags(raw: pd.DataFrame, c: Cols) -> pd.Series:
    single = [col for col in raw.columns if norm(col) == "resourcetags"]
    if single:  # CUR 2.0: one JSON column
        def clean(v):
            if pd.isna(v) or not str(v).strip():
                return None
            try:
                d = json.loads(str(v))
            except ValueError:
                return None
            d = {k: x for k, x in d.items() if x not in (None, "")} if isinstance(d, dict) else None
            return json.dumps(d) if d else None
        return raw[single[0]].map(clean).astype("string")
    tag_cols = [col for col in raw.columns if norm(col).startswith("resourcetags")]
    if not tag_cols:
        return pd.Series(pd.NA, index=raw.index, dtype="string")
    keys = [col.split("/", 1)[-1].replace("user:", "", 1) for col in tag_cols]
    values = [raw[col].astype("string").str.strip().tolist() for col in tag_cols]
    out = []
    for row in zip(*values):
        d = {k: v for k, v in zip(keys, row) if not pd.isna(v) and v != ""}
        out.append(json.dumps(d) if d else None)
    return pd.Series(out, index=raw.index, dtype="string")


def map_aws(raw: pd.DataFrame, strict_commitments=False):
    """Convert a raw AWS CUR DataFrame to an Arrow table with the project's FOCUS schema."""
    c = Cols(raw)
    c.require("AWS", *REQUIRED)
    n, ix = len(raw), raw.index
    lt = c.text("lineItem/LineItemType")
    usage_type = c.text("lineItem/UsageType").fillna("")
    product_name = c.text("product/ProductName")
    product_code = c.text("lineItem/ProductCode")
    service = product_name.fillna(product_code)

    # Preserve missing and invalid cost values for validation.
# Genuine zero and negative costs must remain unchanged.

    billed = c.num("lineItem/UnblendedCost").to_numpy()
    ri_eff = c.num("reservation/EffectiveCost").to_numpy()
    sp_eff = c.num("savingsPlan/SavingsPlanEffectiveCost").to_numpy()

    # Treat infinite values as invalid financial data.
    billed = np.where(np.isfinite(billed), billed, np.nan)
    ri_eff = np.where(np.isfinite(ri_eff), ri_eff, np.nan)
    sp_eff = np.where(np.isfinite(sp_eff), sp_eff, np.nan)
    effective = np.select(
        [isin(lt, "DiscountedUsage"), isin(lt, "SavingsPlanCoveredUsage"),
         isin(lt, "SavingsPlanNegation", "RIFee", "SavingsPlanRecurringFee", "SavingsPlanUpfrontFee")],
        [ri_eff, sp_eff, 0.0], default=billed)

    rate = c.num("lineItem/UnblendedRate")
    if strict_commitments:

        ri_unused = (
            c.num(
                "reservation/UnusedAmortizedUpfrontFeeForBillingPeriod"
            ).to_numpy()
            +
            c.num(
                "reservation/UnusedRecurringFee"
            ).to_numpy()
        )

        sp_unused = (
            c.num(
                "savingsPlan/TotalCommitmentToDate"
            ).to_numpy()
            -
            c.num(
                "savingsPlan/UsedCommitment"
            ).to_numpy()
        )

        unresolved_ri = (
            isin(lt, "RIFee")
            & (
                ~np.isfinite(ri_unused)
                | (ri_unused != 0)
            )
        )

        unresolved_sp = (
            isin(lt, "SavingsPlanRecurringFee")
            & (
                ~np.isfinite(sp_unused)
                | (sp_unused != 0)
            )
        )

        # Quarantine commitment costs that cannot yet
        # be allocated safely in the current row model.
        effective = np.where(
            unresolved_ri | unresolved_sp,
            np.nan,
            effective
        )
    amount = c.num("lineItem/UsageAmount")
    usage_like = isin(lt, *USAGE_LIKE)
    priced = isin(lt, "Usage", "DiscountedUsage", "SavingsPlanCoveredUsage")
    ok = priced & (rate.fillna(0).to_numpy() > 0) & amount.notna().to_numpy()
    contracted = np.where(ok, rate.fillna(0).to_numpy() * amount.fillna(0).to_numpy(),
                          np.where(isin(lt, "SavingsPlanNegation"), billed, effective))

    public = c.num("pricing/publicOnDemandCost")
    list_cost = np.where(public.notna().to_numpy(), public.fillna(0).to_numpy(), billed)

    spot = usage_type.str.contains("SpotUsage", regex=False).fillna(False).to_numpy(dtype=bool)
    pricing_cat = np.select(
        [spot & usage_like, isin(lt, *COMMITTED_LINES), isin(lt, "Usage", "Fee")],
        ["Dynamic", "Committed", "Standard"],
        default=np.where(lt.notna().to_numpy(), "Other", None))

    category = np.select([isin(lt, *RESERVATION_LINES), isin(lt, *SAVINGS_PLAN_LINES)],
                         ["Usage", "Spend"], default=None)
    ctype = np.select([isin(lt, *RESERVATION_LINES), isin(lt, *SAVINGS_PLAN_LINES)],
                      ["Reservation", "Savings Plan"], default=None)
    cid = np.where(isin(lt, *RESERVATION_LINES), c.text("reservation/ReservationARN").to_numpy(object),
                   np.where(isin(lt, *SAVINGS_PLAN_LINES), c.text("savingsPlan/SavingsPlanARN").to_numpy(object), None))
    status = np.where(isin(lt, "DiscountedUsage", "SavingsPlanCoveredUsage"), "Used", None)

    svc_cat = lookup(service.map(lambda s: norm(s) if not pd.isna(s) else None), SERVICE_CATEGORY, default="Other")
    svc_cat = svc_cat.mask(svc_cat.eq("Other") & product_code.map(lambda s: norm(s) in SERVICE_CATEGORY if not pd.isna(s) else False),
                           lookup(product_code.map(lambda s: norm(s) if not pd.isna(s) else None), SERVICE_CATEGORY))
    svc_cat = svc_cat.mask(usage_type.str.contains("EBS:", regex=False).fillna(False), "Storage")

    region = c.text("product/region", "product/region_code")
    sku = c.text("product/sku")
    rate_code = c.text("pricing/RateCode")
    unit = c.text("pricing/unit")
    payer = c.text("bill/PayerAccountId")

    return finalize({
        "AvailabilityZone": c.text("lineItem/AvailabilityZone"),
        "BilledCost": billed,
        "BillingAccountId": payer,
        "BillingAccountName": c.text("bill/PayerAccountName"),
        "BillingCurrency": c.text("lineItem/CurrencyCode").str.upper(),
        "BillingPeriodEnd": c.time("bill/BillingPeriodEndDate"),
        "BillingPeriodStart": c.time("bill/BillingPeriodStartDate"),
        "ChargeCategory": lookup(lt, CATEGORY),
        "ChargeDescription": c.text("lineItem/LineItemDescription"),
        "ChargeFrequency": lookup(lt, FREQUENCY),
        "ChargePeriodEnd": c.time("lineItem/UsageEndDate"),
        "ChargePeriodStart": c.time("lineItem/UsageStartDate"),
        "CommitmentDiscountCategory": pd.Series(category, index=ix, dtype="string"),
        "CommitmentDiscountId": pd.Series(cid, index=ix, dtype="string"),
        "CommitmentDiscountStatus": pd.Series(status, index=ix, dtype="string"),
        "CommitmentDiscountType": pd.Series(ctype, index=ix, dtype="string"),
        "ConsumedQuantity": amount,
        "ConsumedUnit": unit,
        "ContractedCost": contracted,
        "ContractedUnitPrice": rate,
        "EffectiveCost": effective,
        "InvoiceIssuerName": c.text("bill/InvoicingEntity").fillna("Amazon Web Services, Inc."),
        "ListCost": list_cost,
        "ListUnitPrice": c.num("pricing/publicOnDemandRate"),
        "PricingCategory": pd.Series(pricing_cat, index=ix, dtype="string"),
        "PricingQuantity": amount,
        "PricingUnit": unit,
        "ProviderName": pd.Series(PROVIDER, index=ix, dtype="string"),
        "PublisherName": c.text("lineItem/LegalEntity").fillna("Amazon Web Services, Inc."),
        "RegionId": region,
        "RegionName": c.text("product/location").fillna(region),
        "ResourceId": c.text("lineItem/ResourceId"),
        "ServiceCategory": svc_cat,
        "ServiceName": service,
        "SkuId": sku,
        "SkuPriceId": (sku + "." + rate_code),
        "SubAccountId": c.text("lineItem/UsageAccountId"),
        "SubAccountName": c.text("lineItem/UsageAccountName"),
        "Tags": _tags(raw, c),
    }, n, ix)
