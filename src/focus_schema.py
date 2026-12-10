"""FOCUS 1.0 schema (as it appears in the FinOps Foundation sample data).

Verify against the official spec: https://focus.finops.org
"""
import pyarrow as pa

TS = pa.timestamp("us", tz="UTC")
S = pa.string()
COST = pa.decimal128(28, 11)
QTY_CONSUMED = pa.decimal128(38, 15)
QTY_PRICING = pa.decimal128(38, 11)
LIST_PRICE = pa.decimal128(38, 17)

# (column, arrow type, mandatory in FOCUS 1.0?)
COLUMNS = [
    ("AvailabilityZone", S, False),
    ("BilledCost", COST, True),
    ("BillingAccountId", S, True),
    ("BillingAccountName", S, False),
    ("BillingCurrency", S, True),
    ("BillingPeriodEnd", TS, True),
    ("BillingPeriodStart", TS, True),
    ("ChargeCategory", S, True),
    ("ChargeClass", S, False),
    ("ChargeDescription", S, True),
    ("ChargeFrequency", S, False),
    ("ChargePeriodEnd", TS, True),
    ("ChargePeriodStart", TS, True),
    ("CommitmentDiscountCategory", S, False),
    ("CommitmentDiscountId", S, False),
    ("CommitmentDiscountName", S, False),
    ("CommitmentDiscountStatus", S, False),
    ("CommitmentDiscountType", S, False),
    ("ConsumedQuantity", QTY_CONSUMED, False),
    ("ConsumedUnit", S, False),
    ("ContractedCost", COST, True),
    ("ContractedUnitPrice", COST, False),
    ("EffectiveCost", COST, True),
    ("InvoiceIssuerName", S, True),
    ("ListCost", COST, True),
    ("ListUnitPrice", LIST_PRICE, False),
    ("PricingCategory", S, False),
    ("PricingQuantity", QTY_PRICING, False),
    ("PricingUnit", S, False),
    ("ProviderName", S, True),
    ("PublisherName", S, True),
    ("RegionId", S, False),
    ("RegionName", S, False),
    ("ResourceId", S, False),
    ("ResourceName", S, False),
    ("ResourceType", S, False),
    ("ServiceCategory", S, True),
    ("ServiceName", S, True),
    ("SkuId", S, False),
    ("SkuPriceId", S, False),
    ("SubAccountId", S, False),
    ("SubAccountName", S, False),
    ("Tags", S, False),
]
# Non-FOCUS source column kept under the x_ prefix (FOCUS reserves x_ for custom columns)
RENAMES = {"Id": "x_SourceRowId"}

NAMES = [c[0] for c in COLUMNS]
MANDATORY = [c[0] for c in COLUMNS if c[2]]
TYPES = {c[0]: c[1] for c in COLUMNS}
STRING_COLS = [n for n, t, _ in COLUMNS if t == S]
TS_COLS = [n for n, t, _ in COLUMNS if t == TS]

ENUMS = {
    "ChargeCategory": ["Usage", "Purchase", "Tax", "Credit", "Adjustment"],
    "ChargeClass": ["Correction"],
    "ChargeFrequency": ["One-Time", "Recurring", "Usage-Based"],
    "CommitmentDiscountCategory": ["Spend", "Usage"],
    "CommitmentDiscountStatus": ["Used", "Unused"],
    "PricingCategory": ["Standard", "Dynamic", "Committed", "Other"],
    "ServiceCategory": [
        "AI and Machine Learning", "Analytics", "Business Applications", "Compute",
        "Databases", "Developer Tools", "Identity", "Integration", "Internet of Things",
        "Management and Governance", "Media", "Migration", "Mobile", "Multicloud",
        "Networking", "Security", "Storage", "Web", "Other",
    ],
}
# Well-known spelling variants we can fix safely (lower-case key -> canonical value)
ALIASES = {"ServiceCategory": {"others": "Other"}}

OUT_SCHEMA = pa.schema(
    [pa.field("x_SourceRowId", pa.int64())] + [pa.field(n, t) for n, t, _ in COLUMNS]
    + [pa.field("x_QualityFlags", S)]
)
QUARANTINE_SCHEMA = OUT_SCHEMA.append(pa.field("x_RejectReasons", S))
