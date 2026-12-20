# Azure -> FOCUS 1.0 mapping

Source: Azure Cost Management export (cost details). Target: the FOCUS 1.0 schema in `src/focus_schema.py`.
This file is generated from the `MAPPING` table in the mapping code (`python -m src.mappings.docs`). Do not edit it by hand.

## Column mapping

| FOCUS column | Source column | Rule |
|---|---|---|
| `x_SourceRowId` | (row number) | Position of the row in the input file |
| `AvailabilityZone` | - | Not mapped (empty) |
| `BilledCost` | costInBillingCurrency | Copy. Refunds are already negative in the export, the sign is kept |
| `BillingAccountId` | billingAccountId | Copy as text |
| `BillingAccountName` | billingAccountName | Copy |
| `BillingCurrency` | billingCurrencyCode / billingCurrency | Copy (3-letter code) |
| `BillingPeriodEnd` | billingPeriodEndDate | Parse as UTC and add 1 day (the export gives the last day, FOCUS wants the exclusive end) |
| `BillingPeriodStart` | billingPeriodStartDate | Parse as UTC timestamp |
| `ChargeCategory` | chargeType | Usage/UnusedReservation/UnusedSavingsPlan -> Usage; Purchase -> Purchase; Tax -> Tax; Refund/RoundingAdjustment -> Adjustment; anything else stays empty (row is quarantined, never guessed) |
| `ChargeClass` | - | Not mapped (empty) |
| `ChargeDescription` | productName (or meterName) | Copy |
| `ChargeFrequency` | frequency | UsageBased -> Usage-Based, OneTime -> One-Time, Recurring -> Recurring; empty on Usage lines -> Usage-Based |
| `ChargePeriodEnd` | date | Date at 00:00 UTC plus 1 day |
| `ChargePeriodStart` | date | Date at 00:00 UTC |
| `CommitmentDiscountCategory` | pricingModel | Reservation -> Usage; SavingsPlan -> Spend |
| `CommitmentDiscountId` | benefitId (or reservationId) | Copy when pricingModel is Reservation or SavingsPlan |
| `CommitmentDiscountName` | benefitName (or reservationName) | Copy when pricingModel is Reservation or SavingsPlan |
| `CommitmentDiscountStatus` | chargeType | UnusedReservation / UnusedSavingsPlan -> Unused; other committed usage lines -> Used; purchases stay empty |
| `CommitmentDiscountType` | pricingModel | Reservation -> Reservation; SavingsPlan -> Savings Plan |
| `ConsumedQuantity` | quantity | Copy as number |
| `ConsumedUnit` | unitOfMeasure | Copy |
| `ContractedCost` | quantity x unitPrice | If unitPrice is empty or 0, use BilledCost |
| `ContractedUnitPrice` | unitPrice | Copy as number |
| `EffectiveCost` | costInBillingCurrency | Copy; a one-time Purchase of a Reservation or Savings Plan gets 0 (its cost is spread over the usage it covers) |
| `InvoiceIssuerName` | - | Fixed value 'Microsoft' |
| `ListCost` | quantity x payGPrice | If payGPrice is empty or 0, use BilledCost |
| `ListUnitPrice` | payGPrice | Copy as number |
| `PricingCategory` | pricingModel | OnDemand -> Standard; Reservation/SavingsPlan -> Committed; Spot -> Dynamic; empty on usage lines -> Standard; other lines (tax, refund) -> Other |
| `PricingQuantity` | quantity | Copy as number |
| `PricingUnit` | unitOfMeasure | Copy |
| `ProviderName` | - | Fixed value 'Microsoft' |
| `PublisherName` | publisherName / publisherType | Marketplace seller name when publisherType is not Azure, otherwise 'Microsoft' |
| `RegionId` | resourceLocation | Copy |
| `RegionName` | resourceLocation | Lookup table of common regions; otherwise the region id |
| `ResourceId` | resourceId | Copy |
| `ResourceName` | resourceId | Last part of the path |
| `ResourceType` | resourceId | The 'namespace/type' part of the path, e.g. microsoft.storage/storageaccounts |
| `ServiceCategory` | meterCategory (fallback serviceFamily) | Lookup table; unknown -> serviceFamily if it is a FOCUS category; else Other |
| `ServiceName` | meterCategory | Copy |
| `SkuId` | meterId | Copy |
| `SkuPriceId` | meterId | Copy (the FinOps Foundation sample uses the same value) |
| `SubAccountId` | subscriptionId / subscriptionGuid | Prefix with /subscriptions/ unless already an ARM id |
| `SubAccountName` | subscriptionName | Copy |
| `Tags` | tags | Wrap in braces when missing, check it is valid JSON, otherwise empty |

## Provider-specific cost fields

- **BilledCost** is `costInBillingCurrency`, the amount charged in the billing currency.
- **ListCost** is quantity x `payGPrice` (pay-as-you-go price), and **ContractedCost** is quantity x `unitPrice` (your negotiated price). When a price is 0 or missing, the mapping falls back to BilledCost.
- **EffectiveCost** is the amortized cost. Azure only gives reservation and savings plan usage a cost in the *amortized* export. In the *actual cost* export that usage costs 0 and the purchase carries the money.
  This mapping therefore sets EffectiveCost to 0 on a one-time reservation or savings plan Purchase, to avoid counting the money twice.
- Refunds and credits are already negative in the export, so signs are kept as given.
- Unused reservation or savings plan hours (`UnusedReservation`, `UnusedSavingsPlan`) become Usage charges with CommitmentDiscountStatus = Unused.

## Assumptions to confirm with the team or the FOCUS spec

- Whether Refund should be Adjustment (used here) or Credit.
- The export gives prices in the pricing currency; this mapping assumes billing and pricing currency are the same.
- ServiceName uses meterCategory. Microsoft's own FOCUS export uses a different service-name table, so a few names will differ from the FinOps Foundation sample.
- Date formats: ISO dates (2026-09-18) are expected.
