# AWS -> FOCUS 1.0 mapping

Source: AWS Cost and Usage Report (CUR). Target: the FOCUS 1.0 schema in `src/focus_schema.py`.
This file is generated from the `MAPPING` table in the mapping code (`python -m src.mappings.docs`). Do not edit it by hand.

## Column mapping

| FOCUS column | Source column | Rule |
|---|---|---|
| `x_SourceRowId` | (row number) | Position of the row in the input file |
| `AvailabilityZone` | lineItem/AvailabilityZone | Copy |
| `BilledCost` | lineItem/UnblendedCost | The amount on the invoice line (0 for reservation-covered usage) |
| `BillingAccountId` | bill/PayerAccountId | Copy as text |
| `BillingAccountName` | bill/PayerAccountName | Copy if the column exists, otherwise empty |
| `BillingCurrency` | lineItem/CurrencyCode | Copy (3-letter code) |
| `BillingPeriodEnd` | bill/BillingPeriodEndDate | Parse as UTC timestamp |
| `BillingPeriodStart` | bill/BillingPeriodStartDate | Parse as UTC timestamp |
| `ChargeCategory` | lineItem/LineItemType | Usage/DiscountedUsage/SavingsPlanCoveredUsage/SavingsPlanNegation -> Usage; Fee/RIFee/SavingsPlan fees -> Purchase; Tax -> Tax; Credit/discounts -> Credit; Refund -> Adjustment; anything else stays empty (row is quarantined, never guessed) |
| `ChargeClass` | - | Not mapped (empty) |
| `ChargeDescription` | lineItem/LineItemDescription | Copy |
| `ChargeFrequency` | lineItem/LineItemType | Usage and Tax -> Usage-Based; Fee/RIFee/SP recurring fee -> Recurring; SP upfront fee, Credit, Refund -> One-Time |
| `ChargePeriodEnd` | lineItem/UsageEndDate | Parse as UTC timestamp |
| `ChargePeriodStart` | lineItem/UsageStartDate | Parse as UTC timestamp |
| `CommitmentDiscountCategory` | LineItemType | Reservation lines -> Usage; Savings Plan lines -> Spend |
| `CommitmentDiscountId` | reservation/ReservationARN or savingsPlan/SavingsPlanARN | Copy the matching ARN |
| `CommitmentDiscountName` | - | Not mapped (empty) |
| `CommitmentDiscountStatus` | LineItemType | DiscountedUsage / SavingsPlanCoveredUsage -> Used; otherwise empty |
| `CommitmentDiscountType` | LineItemType | Reservation lines -> Reservation; Savings Plan lines -> Savings Plan |
| `ConsumedQuantity` | lineItem/UsageAmount | Copy as number |
| `ConsumedUnit` | pricing/unit | Copy |
| `ContractedCost` | lineItem/UnblendedRate x lineItem/UsageAmount | Usage, DiscountedUsage and SavingsPlanCoveredUsage lines with a rate > 0: rate x amount; SavingsPlanNegation: same as BilledCost; all other lines: same as EffectiveCost |
| `ContractedUnitPrice` | lineItem/UnblendedRate | Copy as number |
| `EffectiveCost` | depends on line type | Usage -> UnblendedCost; DiscountedUsage -> reservation/EffectiveCost; SavingsPlanCoveredUsage -> savingsPlan/SavingsPlanEffectiveCost; Negation, RIFee and Savings Plan fees -> 0 (their cost is already inside the amortized usage lines); everything else -> UnblendedCost |
| `InvoiceIssuerName` | bill/InvoicingEntity | Copy; default 'Amazon Web Services, Inc.' if the column is missing |
| `ListCost` | pricing/publicOnDemandCost | Copy; if empty use BilledCost |
| `ListUnitPrice` | pricing/publicOnDemandRate | Copy as number |
| `PricingCategory` | LineItemType + lineItem/UsageType | UsageType contains 'SpotUsage' -> Dynamic; commitment lines -> Committed; Usage and Fee -> Standard; Tax, Credit, Refund -> Other |
| `PricingQuantity` | lineItem/UsageAmount | Copy as number |
| `PricingUnit` | pricing/unit | Copy |
| `ProviderName` | - | Fixed value 'AWS' |
| `PublisherName` | lineItem/LegalEntity | Copy (shows the Marketplace seller, e.g. Datadog Inc.); default 'Amazon Web Services, Inc.' |
| `RegionId` | product/region | Copy |
| `RegionName` | product/location | Copy; if empty use the region id |
| `ResourceId` | lineItem/ResourceId | Copy |
| `ResourceName` | - | Not mapped (empty) |
| `ResourceType` | - | Not mapped (empty) |
| `ServiceCategory` | product/ProductName (or lineItem/ProductCode) | Lookup table; UsageType containing 'EBS:' -> Storage; unknown service -> Other |
| `ServiceName` | product/ProductName | Copy; if empty use lineItem/ProductCode |
| `SkuId` | product/sku | Copy |
| `SkuPriceId` | product/sku + pricing/RateCode | 'sku.RateCode' when both exist, otherwise empty |
| `SubAccountId` | lineItem/UsageAccountId | Copy as text |
| `SubAccountName` | lineItem/UsageAccountName | Copy if the column exists, otherwise empty |
| `Tags` | resourceTags/user:* columns (or resource_tags) | Combine into one JSON object, skipping empty tags |

## Provider-specific cost fields

- **BilledCost** is what AWS invoices. Reservation-covered usage is billed at 0.
- **EffectiveCost** is the amortized cost. For reservation and Savings Plan usage it comes from the discount columns, not from UnblendedCost.
  Commitment purchase lines (RIFee, Savings Plan fees) and negation lines get 0, because their cost is already spread over the usage they cover. Counting both would double the spend.
- **ListCost** is the public on-demand price (`pricing/publicOnDemandCost`), and **ContractedCost** is the negotiated rate times the quantity, before commitment discounts.
- Credits, refunds and taxes are separate charge categories. Their costs keep the sign given by AWS (credits and refunds are negative).

## Assumptions to confirm with the team or the FOCUS spec

- Which `LineItemType` values count as Credit versus Adjustment (EdpDiscount, PrivateRateDiscount, BundledDiscount, Refund).
- The unused part of a reservation (RIFee) and Savings Plan commitment: this mapping gives them EffectiveCost 0 (a simplification).
- ContractedCost for commitment-covered usage uses UnblendedRate x UsageAmount; check this against the FOCUS spec definition.
- SkuPriceId is only an approximation of the three-part id used in the FinOps Foundation sample data.
