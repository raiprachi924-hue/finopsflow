# FOCUS Data Quality Report

- Input: `data/raw/focus_sample_100000.csv.gz`
- Mode: strict
- Rows read: **100,000**
- Rows kept (clean): **99,303**
- Rows quarantined: **697** (0.70%)
- Time: 5.59s

## Automatic fixes applied

- `standardized_spelling:ChargeCategory`: 2 values
- `standardized_spelling:ChargeFrequency`: 683 values
- `standardized_spelling:PricingCategory`: 2 values
- `standardized_spelling:ServiceCategory`: 7 values

## Rule violations

| Rule | Severity | Rows | Meaning |
|---|---|---|---|
| `null:BillingCurrency` | ERROR | 4 | mandatory column BillingCurrency is empty |
| `null:ChargeDescription` | ERROR | 1 | mandatory column ChargeDescription is empty |
| `null:ContractedCost` | ERROR | 683 | mandatory column ContractedCost is empty |
| `null:InvoiceIssuerName` | ERROR | 2 | mandatory column InvoiceIssuerName is empty |
| `null:ListCost` | ERROR | 6 | mandatory column ListCost is empty |
| `null:PublisherName` | ERROR | 12 | mandatory column PublisherName is empty |
| `null:ServiceCategory` | ERROR | 27 | mandatory column ServiceCategory is empty |
| `enum:ServiceCategory` | ERROR | 2 | ServiceCategory not in the allowed FOCUS values |
| `consistency:negative_usage_cost` | WARN | 1,509 | Usage charge with negative EffectiveCost |
| `consistency:charge_outside_billing_period` | WARN | 37 | Charge period lies outside the billing period |

## Quarantined rows by provider

| Provider | Reasons | Rows |
|---|---|---|
| Oracle | `null:ContractedCost` | 647 |
| Oracle | `null:ContractedCost;null:ServiceCategory` | 26 |
| Microsoft | `null:PublisherName` | 11 |
| Oracle | `null:ContractedCost;null:ListCost` | 6 |
| Oracle | `null:BillingCurrency;null:ContractedCost` | 3 |
| Google Cloud | `null:InvoiceIssuerName;enum:ServiceCategory` | 2 |
| Oracle | `null:BillingCurrency;null:ContractedCost;null:ServiceCategory` | 1 |
| Microsoft | `null:ChargeDescription;null:PublisherName` | 1 |

## EffectiveCost by provider (kept vs quarantined)

| Provider | Kept | Quarantined |
|---|---|---|
| AWS | 304.32 | 0.00 |
| Google Cloud | 0.00 | 0.00 |
| Microsoft | 567.22 | 20.06 |
| Oracle | 0.00 | 23.00 |
