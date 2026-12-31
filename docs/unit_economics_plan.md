# Unit Economics Plan

## Objective

Extend FinOpsFlow from cloud-cost reporting to unit economics by allocating net cloud spend to measurable business units and comparing cost with usage and, when available, revenue or delivery volume.

The initial implementation will be cost-first because the FOCUS sample contains billing and usage fields but no authoritative customer or revenue data.

## Scope

### In scope

- Define unit economics grains and measures.
- Map FOCUS charge lines to business units through existing account, service, resource, region, and tag fields.
- Produce cost-per-account, cost-per-resource, cost-per-service, cost-per-active-day, and cost-per-usage-unit metrics.
- Separate effective, billed, contracted, list, and negative-cost behavior.
- Expose sensitivity to exact-duplicate charge lines.
- Validate totals against the source and reconciliation models.

### Out of scope for the first release

- Revenue recognition or profitability claims without a validated revenue source.
- Automatic customer attribution from incomplete or inconsistent tags.
- Cross-currency aggregation.
- Forecasting beyond a repeatable baseline.

## Available Inputs

The primary grain is one clean FOCUS charge line from `stg_focus_billing`:

- Cost: `effective_cost`, `billed_cost`, `contracted_cost`, and `list_cost`
- Usage: `consumed_quantity` and `consumed_unit`
- Pricing: `pricing_quantity` and `pricing_unit`
- Allocation dimensions: provider, billing account, sub-account, service, region, resource, SKU, and tags
- Time: charge date, charge-period boundaries, and billing-period boundaries
- Currency: `billing_currency`
- Quality: duplicate and quarantine indicators

Quarantined rows remain excluded from spend calculations. Exact duplicates remain in the dataset and are reported separately.

## Proposed Grains

| Table or view | Grain | Primary use |
|---|---|---|
| `fct_unit_charge` | One charge line | Auditable source for unit economics |
| `agg_unit_resource_daily` | Date, allocation unit, resource, currency | Daily resource cost |
| `agg_unit_service_daily` | Date, allocation unit, service, currency | Daily service cost |
| `agg_unit_account_monthly` | Month, billing account, currency | Account-level economics |
| `agg_unit_business_monthly` | Month, business unit, currency | Executive and product reporting |

The allocation unit will be a stable, explicit key derived by the following precedence:

1. A governed business-unit tag.
2. Sub-account, when a tag is absent.
3. Billing account, as the fallback.
4. `unallocated`, for records with no usable allocation key.

Tag parsing and fallback policy must be implemented once and reused by dbt and documentation. The policy should be configurable so it can change without rebuilding upstream FOCUS models.

## Core Measures

Use decimal arithmetic and retain the source currency in every aggregate.

- `net_effective_cost = sum(effective_cost)`
- `gross_positive_cost = sum(effective_cost) where effective_cost > 0`
- `credits_and_adjustments = sum(effective_cost) where effective_cost < 0`
- `deduplicated_cost = net_effective_cost - duplicate_effective_cost`
- `usage_quantity = sum(consumed_quantity)`
- `cost_per_usage_unit = net_effective_cost / nullif(usage_quantity, 0)`
- `cost_per_charge_line = net_effective_cost / charge_line_count`
- `cost_per_resource = net_effective_cost / nullif(resource_count, 0)`
- `cost_per_active_day = net_effective_cost / nullif(active_day_count, 0)`
- `cost_per_allocated_unit = net_effective_cost / allocated_unit_count`

Do not report `cost_per_usage_unit` when quantity is missing, zero, or measured in an incompatible unit. Store the quantity unit alongside the metric.

## Optional Revenue and Volume Measures

Add these only after a reliable join key and attribution grain are documented:

- `revenue`
- `gross_margin`
- `gross_margin_percent`
- `cloud_cost_per_customer`
- `cloud_cost_per_transaction`
- `cloud_cost_per_order`
- `cloud_cost_percent_of_revenue`

Candidate formulas:

- `gross_margin = revenue - net_effective_cost`
- `gross_margin_percent = gross_margin / nullif(revenue, 0)`
- `cloud_cost_percent_of_revenue = net_effective_cost / nullif(revenue, 0)`

Revenue joins must never infer or allocate values without an explicit mapping table. Values from different billing periods or currencies require documented conversion rules.

## Implementation Plan

### Phase 1: Measure and allocation contract

1. Document canonical measure definitions and decimal precision.
2. Confirm approved business-unit tag names and fallback ownership.
3. Create an allocation mapping table, if mappings extend beyond FOCUS dimensions.
4. Record currency, unit, period, and duplicate behavior as metadata.

### Phase 2: dbt staging and facts

1. Extend `stg_focus_billing` with parsed allocation fields only if they do not belong in the existing staging contract.
2. Add a dedicated allocation mapping model.
3. Add `fct_unit_charge` with one row per FOCUS charge line and a non-null allocation key.
4. Preserve charge-line-level lineage and source identifiers.

### Phase 3: Aggregations

1. Build resource-daily and service-daily aggregates.
2. Build account-monthly and business-unit-monthly aggregates.
3. Add denominator counts and usage units to every grain.
4. Include positive, negative, duplicate, and total effective cost in each relevant aggregate.

### Phase 4: Reporting

1. Export CSV reports for business-unit, account, resource, service, and usage economics.
2. Add a reconciliation report between unit aggregates and `fct_daily_cost`.
3. Generate an allocation-quality report for tag coverage and fallback use.
4. Publish examples with the sample limitations clearly stated.

### Phase 5: Tests and operations

1. Test total effective cost preservation across allocation.
2. Test that each charge line is allocated exactly once.
3. Test currency isolation.
4. Test duplicate inclusion and deduplicated sensitivity.
5. Test missing usage, zero usage, mixed units, and negative cost.
6. Add dbt freshness and source expectations where ingestion has a known cadence.

## Reconciliation Rules

For each charge date and billing currency:

```text
sum(all unit allocation effective_cost)
= sum(fct_daily_cost.total_effective_cost)
```

For any allocation view:

```text
direct allocation rows + unallocated allocation rows
= clean charge-line count
```

No reconciliation may use rounding before the final report output. Report displays may round only after exact aggregates are reconciled.

## Quality Gates

- Every allocation key is non-null.
- `unallocated` percentage is reported and monitored.
- Every unit economics metric includes its currency or unit.
- Negative-cost lines are included and distinguishable.
- Duplicate sensitivity is available at every cost level.
- Unit economics totals reconcile to the clean FOCUS source.
- Mixed usage units are not combined without conversion.

## Deliverables

- Allocation and attribution design documentation.
- dbt staging or fact models for allocation.
- Daily and monthly unit economics aggregates.
- Allocation and reconciliation test suite.
- CSV outputs and a concise results summary.
- A list of required fields that are not available in the current sample.

## Acceptance Criteria

The feature is complete when:

1. The sample data produces repeatable unit-cost aggregates by configured allocation key.
2. The allocation reconciles to existing cost totals.
3. Missing, duplicate, negative, and mixed-unit cases are tested.
4. The output clearly distinguishes spend metrics from revenue or margin metrics.
5. The documentation explains the one-month sample and does not present unit economics as production performance.
