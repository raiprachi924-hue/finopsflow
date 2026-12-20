"""Azure Cost Management export (cost details) -> FOCUS 1.0.

Accepts EA-style headers (CostInBillingCurrency, BillingCurrencyCode) and MCA-style headers
(costInBillingCurrency, billingCurrency); matching ignores case.
Use the AMORTIZED cost export if you want reservation / savings plan usage to carry cost.
Run `python -m src.mappings.docs` to regenerate docs/azure_mapping.md from MAPPING below.
"""
import json
import numpy as np
import pandas as pd
from .common import Cols, norm, isin, lookup, finalize

PROVIDER = "Microsoft"

REQUIRED = ["Date", "ChargeType", "MeterCategory", "SubscriptionId|SubscriptionGuid",
            "CostInBillingCurrency", "BillingAccountId", "BillingPeriodStartDate", "BillingPeriodEndDate"]

CATEGORY = {"Usage": "Usage", "UnusedReservation": "Usage", "UnusedSavingsPlan": "Usage",
            "Purchase": "Purchase", "Tax": "Tax", "Refund": "Adjustment", "RoundingAdjustment": "Adjustment"}
FREQUENCY = {"UsageBased": "Usage-Based", "OneTime": "One-Time", "Recurring": "Recurring"}
PRICING = {"OnDemand": "Standard", "Reservation": "Committed", "SavingsPlan": "Committed", "Spot": "Dynamic"}

_SERVICE_CATEGORY = {
    "Virtual Machines": "Compute", "Virtual Machine Scale Sets": "Compute", "Functions": "Compute",
    "Azure Kubernetes Service": "Compute", "Storage": "Storage", "Storage Accounts": "Storage",
    "SQL Database": "Databases", "Azure SQL Database": "Databases", "Azure Cosmos DB": "Databases",
    "Bandwidth": "Networking", "Virtual Network": "Networking", "Load Balancer": "Networking",
    "IP Addresses": "Networking", "Azure Monitor": "Management and Governance",
    "Log Analytics": "Management and Governance", "Azure Synapse Analytics": "Analytics",
    "Microsoft Fabric": "Analytics", "Azure App Service": "Web", "Azure Machine Learning": "AI and Machine Learning",
    "Key Vault": "Security", "Service Bus": "Integration",
}
SERVICE_CATEGORY = {norm(k): v for k, v in _SERVICE_CATEGORY.items()}
FAMILY_ALIASES = {"aiandmachinelearning": "AI and Machine Learning", "aimachinelearning": "AI and Machine Learning"}
ALLOWED = ["AI and Machine Learning", "Analytics", "Business Applications", "Compute", "Databases", "Developer Tools",
           "Identity", "Integration", "Internet of Things", "Management and Governance", "Media", "Migration",
           "Mobile", "Multicloud", "Networking", "Security", "Storage", "Web", "Other"]
FAMILY = {norm(a): a for a in ALLOWED}
FAMILY.update(FAMILY_ALIASES)

REGION_NAMES = {"eastus": "East US", "eastus2": "East US 2", "westus": "West US", "westus2": "West US 2",
                "westus3": "West US 3", "centralus": "Central US", "canadacentral": "Canada Central",
                "northeurope": "North Europe", "westeurope": "West Europe", "uksouth": "UK South",
                "centralindia": "Central India", "southindia": "South India", "japaneast": "Japan East",
                "southeastasia": "Southeast Asia", "australiaeast": "Australia East"}

MAPPING = {
    "x_SourceRowId": ("(row number)", "Position of the row in the input file"),
    "AvailabilityZone": ("-", "Not mapped (empty)"),
    "BilledCost": ("costInBillingCurrency", "Copy. Refunds are already negative in the export, the sign is kept"),
    "BillingAccountId": ("billingAccountId", "Copy as text"),
    "BillingAccountName": ("billingAccountName", "Copy"),
    "BillingCurrency": ("billingCurrencyCode / billingCurrency", "Copy (3-letter code)"),
    "BillingPeriodEnd": ("billingPeriodEndDate", "Parse as UTC and add 1 day (the export gives the last day, FOCUS wants the exclusive end)"),
    "BillingPeriodStart": ("billingPeriodStartDate", "Parse as UTC timestamp"),
    "ChargeCategory": ("chargeType", "Usage/UnusedReservation/UnusedSavingsPlan -> Usage; Purchase -> Purchase; Tax -> Tax; "
                       "Refund/RoundingAdjustment -> Adjustment; anything else stays empty (row is quarantined, never guessed)"),
    "ChargeClass": ("-", "Not mapped (empty)"),
    "ChargeDescription": ("productName (or meterName)", "Copy"),
    "ChargeFrequency": ("frequency", "UsageBased -> Usage-Based, OneTime -> One-Time, Recurring -> Recurring; empty on Usage lines -> Usage-Based"),
    "ChargePeriodEnd": ("date", "Date at 00:00 UTC plus 1 day"),
    "ChargePeriodStart": ("date", "Date at 00:00 UTC"),
    "CommitmentDiscountCategory": ("pricingModel", "Reservation -> Usage; SavingsPlan -> Spend"),
    "CommitmentDiscountId": ("benefitId (or reservationId)", "Copy when pricingModel is Reservation or SavingsPlan"),
    "CommitmentDiscountName": ("benefitName (or reservationName)", "Copy when pricingModel is Reservation or SavingsPlan"),
    "CommitmentDiscountStatus": ("chargeType", "UnusedReservation / UnusedSavingsPlan -> Unused; other committed usage lines -> Used; purchases stay empty"),
    "CommitmentDiscountType": ("pricingModel", "Reservation -> Reservation; SavingsPlan -> Savings Plan"),
    "ConsumedQuantity": ("quantity", "Copy as number"),
    "ConsumedUnit": ("unitOfMeasure", "Copy"),
    "ContractedCost": ("quantity x unitPrice", "If unitPrice is empty or 0, use BilledCost"),
    "ContractedUnitPrice": ("unitPrice", "Copy as number"),
    "EffectiveCost": ("costInBillingCurrency", "Copy; a one-time Purchase of a Reservation or Savings Plan gets 0 (its cost is spread over the usage it covers)"),
    "InvoiceIssuerName": ("-", "Fixed value 'Microsoft'"),
    "ListCost": ("quantity x payGPrice", "If payGPrice is empty or 0, use BilledCost"),
    "ListUnitPrice": ("payGPrice", "Copy as number"),
    "PricingCategory": ("pricingModel", "OnDemand -> Standard; Reservation/SavingsPlan -> Committed; Spot -> Dynamic; empty on usage lines -> Standard; other lines (tax, refund) -> Other"),
    "PricingQuantity": ("quantity", "Copy as number"),
    "PricingUnit": ("unitOfMeasure", "Copy"),
    "ProviderName": ("-", "Fixed value 'Microsoft'"),
    "PublisherName": ("publisherName / publisherType", "Marketplace seller name when publisherType is not Azure, otherwise 'Microsoft'"),
    "RegionId": ("resourceLocation", "Copy"),
    "RegionName": ("resourceLocation", "Lookup table of common regions; otherwise the region id"),
    "ResourceId": ("resourceId", "Copy"),
    "ResourceName": ("resourceId", "Last part of the path"),
    "ResourceType": ("resourceId", "The 'namespace/type' part of the path, e.g. microsoft.storage/storageaccounts"),
    "ServiceCategory": ("meterCategory (fallback serviceFamily)", "Lookup table; unknown -> serviceFamily if it is a FOCUS category; else Other"),
    "ServiceName": ("meterCategory", "Copy"),
    "SkuId": ("meterId", "Copy"),
    "SkuPriceId": ("meterId", "Copy (the FinOps Foundation sample uses the same value)"),
    "SubAccountId": ("subscriptionId / subscriptionGuid", "Prefix with /subscriptions/ unless already an ARM id"),
    "SubAccountName": ("subscriptionName", "Copy"),
    "Tags": ("tags", "Wrap in braces when missing, check it is valid JSON, otherwise empty"),
}
COST_NOTES = """\
- **BilledCost** is `costInBillingCurrency`, the amount charged in the billing currency.
- **ListCost** is quantity x `payGPrice` (pay-as-you-go price), and **ContractedCost** is quantity x `unitPrice` (your negotiated price). When a price is 0 or missing, the mapping falls back to BilledCost.
- **EffectiveCost** is the amortized cost. Azure only gives reservation and savings plan usage a cost in the *amortized* export. In the *actual cost* export that usage costs 0 and the purchase carries the money.
  This mapping therefore sets EffectiveCost to 0 on a one-time reservation or savings plan Purchase, to avoid counting the money twice.
- Refunds and credits are already negative in the export, so signs are kept as given.
- Unused reservation or savings plan hours (`UnusedReservation`, `UnusedSavingsPlan`) become Usage charges with CommitmentDiscountStatus = Unused.
"""
ASSUMPTIONS = """\
- Whether Refund should be Adjustment (used here) or Credit.
- The export gives prices in the pricing currency; this mapping assumes billing and pricing currency are the same.
- ServiceName uses meterCategory. Microsoft's own FOCUS export uses a different service-name table, so a few names will differ from the FinOps Foundation sample.
- Date formats: ISO dates (2026-09-18) are expected.
"""


def _resource_parts(rid: pd.Series):
    name = rid.str.rstrip("/").str.split("/").str[-1]

    def rtype(v):
        if pd.isna(v) or "/providers/" not in v.lower():
            return None
        tail = v.lower().split("/providers/", 1)[1].split("/")
        return f"{tail[0]}/{tail[1]}" if len(tail) > 1 else tail[0]

    return name, rid.map(rtype).astype("string")


def _tags(v):
    if pd.isna(v) or not str(v).strip():
        return None
    s = str(v).strip()
    if not s.startswith("{"):
        s = "{" + s + "}"
    try:
        d = json.loads(s)
    except ValueError:
        return None
    return json.dumps(d) if isinstance(d, dict) and d else None


def map_azure(raw: pd.DataFrame, cost_basis="legacy"):
    """Convert a raw Azure cost-details DataFrame to an Arrow table with the project's FOCUS schema."""
    c = Cols(raw)
    for req in REQUIRED:
        names = req.split("|")
        if not c.has(*names):
            raise ValueError(f"Azure input is missing required columns: {names}")
    n, ix = len(raw), raw.index

    charge_type = c.text("chargeType")
    pricing_model = c.text("pricingModel")
    qty = c.num("quantity")
    # Preserve missing and invalid Azure costs for validation.
    billed = c.num("costInBillingCurrency").to_numpy()

    # Reject infinite financial values.
    billed = np.where(np.isfinite(billed), billed, np.nan)

    payg = c.num("payGPrice")
    unit_price = c.num("unitPrice")
    list_cost = np.where((payg.fillna(0) > 0).to_numpy() & qty.notna().to_numpy(),
                         qty.fillna(0).to_numpy() * payg.fillna(0).to_numpy(), billed)
    contracted = np.where((unit_price.fillna(0) > 0).to_numpy() & qty.notna().to_numpy(),
                          qty.fillna(0).to_numpy() * unit_price.fillna(0).to_numpy(), billed)
    commitment_purchase = isin(charge_type, "Purchase") & isin(pricing_model, "Reservation", "SavingsPlan")
    # Preserve invalid costs even on commitment purchase rows.
    effective = np.where(
        commitment_purchase & np.isfinite(billed),
        0.0,
        billed
    )
    # Validate the Azure export cost basis.
    if cost_basis not in ("legacy", "actual", "amortized"):
        raise ValueError(
            "Invalid Azure cost basis. "
            "Use legacy, actual or amortized."
        )

    commitment_related = (
        isin(pricing_model, "Reservation", "SavingsPlan")
        | isin(
            charge_type,
            "UnusedReservation",
            "UnusedSavingsPlan"
        )
    )

    if cost_basis == "actual":
        # The actual export does not provide the allocated
        # effective cost for commitment-covered usage.
        effective = np.where(
            commitment_related & ~commitment_purchase,
            np.nan,
            effective
        )

    elif cost_basis == "amortized":
        # Preserve the amortized cost before removing
        # unverified invoice costs.
        effective = np.where(
            commitment_purchase,
            np.nan,
            billed
        )

        # An amortized commitment amount must not be
        # automatically treated as an invoice charge.
        billed = np.where(
            commitment_related,
            np.nan,
            billed
        )
    day = c.time("date").dt.normalize()
    bp_end = c.time("billingPeriodEndDate") + pd.Timedelta(days=1)

    committed = isin(pricing_model, "Reservation", "SavingsPlan")
    usage_row = charge_type.isin(["Usage", "UnusedReservation", "UnusedSavingsPlan"])
    unused = isin(charge_type, "UnusedReservation", "UnusedSavingsPlan")
    benefit_id = c.text("benefitId", "reservationId")
    benefit_name = c.text("benefitName", "reservationName")

    freq = lookup(c.text("frequency"), FREQUENCY)
    freq = freq.mask(freq.isna() & charge_type.isin(["Usage", "UnusedReservation", "UnusedSavingsPlan"]), "Usage-Based")

    meter_cat = c.text("meterCategory")
    family = lookup(c.text("serviceFamily").map(lambda s: norm(s) if not pd.isna(s) else None), FAMILY)
    svc_cat = lookup(meter_cat.map(lambda s: norm(s) if not pd.isna(s) else None), SERVICE_CATEGORY)
    svc_cat = svc_cat.fillna(family).fillna("Other")

    sub = c.text("subscriptionId", "subscriptionGuid")
    sub = sub.mask(sub.notna() & ~sub.str.startswith("/", na=False), "/subscriptions/" + sub)

    rid = c.text("resourceId")
    rname, rtype = _resource_parts(rid)
    loc = c.text("resourceLocation")
    ptype = c.text("publisherType")
    publisher = c.text("publisherName").where(ptype.notna() & (ptype.str.lower() != "azure"), "Microsoft").fillna("Microsoft")
    meter_id = c.text("meterId")
    pm_cat = lookup(pricing_model, PRICING).fillna("Other").mask(pricing_model.isna() & usage_row, "Standard")

    return finalize({
        "BilledCost": billed,
        "BillingAccountId": c.text("billingAccountId"),
        "BillingAccountName": c.text("billingAccountName"),
        "BillingCurrency": c.text("billingCurrencyCode", "billingCurrency").str.upper(),
        "BillingPeriodEnd": bp_end,
        "BillingPeriodStart": c.time("billingPeriodStartDate"),
        "ChargeCategory": lookup(charge_type, CATEGORY),
        "ChargeDescription": c.text("productName").fillna(c.text("meterName")),
        "ChargeFrequency": freq,
        "ChargePeriodEnd": day + pd.Timedelta(days=1),
        "ChargePeriodStart": day,
        "CommitmentDiscountCategory": pd.Series(np.select([isin(pricing_model, "Reservation"), isin(pricing_model, "SavingsPlan")],
                                                          ["Usage", "Spend"], default=None), index=ix, dtype="string"),
        "CommitmentDiscountId": benefit_id.where(committed),
        "CommitmentDiscountName": benefit_name.where(committed),
        "CommitmentDiscountStatus": pd.Series(np.where(committed & usage_row.to_numpy(dtype=bool), np.where(unused, "Unused", "Used"), None), index=ix, dtype="string"),
        "CommitmentDiscountType": pd.Series(np.select([isin(pricing_model, "Reservation"), isin(pricing_model, "SavingsPlan")],
                                                      ["Reservation", "Savings Plan"], default=None), index=ix, dtype="string"),
        "ConsumedQuantity": qty,
        "ConsumedUnit": c.text("unitOfMeasure"),
        "ContractedCost": contracted,
        "ContractedUnitPrice": unit_price,
        "EffectiveCost": effective,
        "InvoiceIssuerName": pd.Series("Microsoft", index=ix, dtype="string"),
        "ListCost": list_cost,
        "ListUnitPrice": payg,
        "PricingCategory": pm_cat,
        "PricingQuantity": qty,
        "PricingUnit": c.text("unitOfMeasure"),
        "ProviderName": pd.Series(PROVIDER, index=ix, dtype="string"),
        "PublisherName": publisher,
        "RegionId": loc,
        "RegionName": lookup(loc, REGION_NAMES).fillna(loc),
        "ResourceId": rid,
        "ResourceName": rname,
        "ResourceType": rtype,
        "ServiceCategory": svc_cat,
        "ServiceName": meter_cat,
        "SkuId": meter_id,
        "SkuPriceId": meter_id,
        "SubAccountId": sub,
        "SubAccountName": c.text("subscriptionName"),
        "Tags": c.text("tags").map(_tags).astype("string"),
    }, n, ix)
