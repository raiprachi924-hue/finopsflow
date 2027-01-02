# FinOpsFlow - Week 4 Business Unit Cost Model

## Member 2 - Business Unit Cost Allocation

## 1. Objective

Prepare standardized business-unit cloud cost data for
the FinOpsFlow Sankey dashboard using dbt and DuckDB.

The model traces cloud spending from providers through
service categories and business units while preserving
financial accuracy and source currency.

## 2. Source Dataset

The input dataset is:

data/parquet/focus_clean.parquet

Dataset inspection results:

- Total clean billing records: 99,303
- Unique billing accounts: 2
- Unique sub-account IDs: 97
- Unique cloud providers: 2
- Unique service categories: 15
- Sub-account coverage: 100%
- Billing account coverage: 100%
- Tag coverage: 68.44%
- Resource coverage: 91.49%

The Week 3 unit economics models and daily active users
dataset are available as supporting inputs.

## 3. Business Unit Mapping Assumption

The billing sample does not contain authoritative
organizational business-unit information.

For demonstration purposes, each sub-account is treated
as a business-unit proxy, pending team approval.

A stable allocation key includes the cloud provider,
billing account and sub-account identifier.

The allocation policy is:

1. Use an approved business-unit tag mapping when available.
2. Otherwise, use the sub-account as a business-unit proxy.
3. Fall back to the billing account if the sub-account
   is missing.
4. Use an unallocated category when no usable account
   identifier exists.

Tag-based mapping is disabled until a governed mapping
has been confirmed.

These proxy assignments must not be represented as actual
organizational departments.

Business unit assignments will be maintained through
a configurable reference mapping dataset.

## 4. Financial Measures

EffectiveCost is the primary cloud spending measure.

Net effective cost equals the sum of all effective costs,
including negative costs, credits and adjustments.

Positive effective costs and negative effective costs
will also be reported separately.

Source cost precision must be preserved until final
aggregation and report presentation.

Amounts from different billing currencies must never
be combined without an explicit currency conversion rule.

Quarantined records are excluded.

Existing duplicate records are retained to preserve
source totals. Duplicate removal must not be performed
silently.

## 5. Cost Allocation Flow

The reporting flow is:

Total Cloud Spend
    -> Cloud Provider
    -> Service Category
    -> Business Unit

Cost per unit is calculated from the business-unit
totals and displayed alongside the final nodes.

Cost per unit is not an additional monetary flow in the
Sankey diagram because its measurement unit differs
from total cloud spending.

## 6. Planned dbt Models

- stg_business_unit_billing
- fct_business_unit_charge
- agg_provider_service_cost
- agg_business_unit_cost
- agg_business_unit_unit_economics
- fct_sankey_cost_flows

All models will be maintained within the existing
dbt_finops project.

Existing Week 3 models will not be replaced.

## 7. Dashboard Data Contract

The proposed Sankey output model is:

fct_sankey_cost_flows

Expected columns:

| Column | Description |
|---|---|
| source | Unique source node identifier |
| target | Unique destination node identifier |
| value | Non-negative monetary flow magnitude |
| signed_value | Signed monetary amount |
| billing_currency | Original billing currency |
| flow_stage | Position of the link in the hierarchy |
| cost_direction | Spend or credit |
| source_label | Human-readable source label |
| target_label | Human-readable target label |
| charge_date | Billing charge date |

Node identifiers must be stable and unique within
their hierarchy.

Positive spend and credits are represented separately
because Sankey visualization libraries generally
require non-negative link values.

For financial reconciliation:

Spend - Credit Magnitude = Net Effective Cost

## 8. Cost Per Unit Metrics

The business-unit economics output will include:

- Business-unit net effective cost
- Distinct resource count
- Active billing day count
- Cost per resource
- Cost per active billing day

Cost per resource equals net effective cost divided by
the number of distinct identifiable resources.

Costs with missing resource identifiers remain included
in net spend. Resource coverage is reported alongside
the metric.

A missing or zero denominator produces a null metric.

The Week 3 daily active users dataset can support
overall user economics reporting.

Business-unit-specific cost per active user must not be
claimed without an approved user-to-business-unit mapping.

## 9. Financial Reconciliation Rules

Every clean source billing record must be represented
exactly once in the business-unit charge model.

For each charge date and currency:

Source net effective cost
    = Business-unit net effective cost

For each Sankey flow stage, date and currency:

Sum of signed link values
    = Source net effective cost

Link values from different flow stages must not be added
together as a single spending total.

Missing allocation identifiers must be retained using
the documented fallback policy.

## 10. Data Quality Requirements

The implementation will validate:

- Source record count preservation
- Unique mapping keys
- Non-null allocation identifiers
- Currency isolation
- Negative cost preservation
- Missing resource identifiers
- Zero-denominator handling
- Financial reconciliation across Sankey stages
- Non-negative visualization link values

## 11. Team Integration

Member 1 provides anomaly detection results separately.

Member 2 provides business-unit cost models and Sankey
flow data.

Member 3 consumes the Sankey data contract and
cost-per-unit metrics for dashboard visualization.

Member 4 verifies overall reconciliation and prepares
the final project demonstration.

## 12. Dataset Limitations

The current sample covers approximately one month.

Business units are inferred demonstration proxies.

No authoritative customer ownership, departmental
ownership or revenue information is available.

The results demonstrate cloud cost allocation and
unit economics modeling rather than actual company
profitability or production performance.