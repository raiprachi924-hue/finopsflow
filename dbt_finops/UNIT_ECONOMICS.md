# FinOpsFlow – Week 3 Unit Economics

## Member 2 – Unit Economics Join and Cost Allocation

### Objective

Join standardized FOCUS cloud billing data with daily active user data and allocate shared compute and database costs across free and premium users.

### Technologies

- Python
- DuckDB
- dbt
- SQL
- Parquet
- Git and GitHub

### Input datasets

1. Normalized billing data: `data/parquet/focus_clean.parquet`
2. Daily active users: `dbt_finops/seeds/daily_active_users.csv`

### Implemented features

- Daily active user preparation and validation.
- Daily compute and database cost aggregation.
- Cloud billing and user activity join.
- User-tier allocation ratios.
- Shared compute cost allocation.
- Shared database cost allocation.
- Unified unit economics model.
- Financial reconciliation and data quality tests.

### Allocation methodology

User-tier allocation ratio = Active users in the tier / Total daily active users.

Allocated cost = Shared infrastructure cost × User-tier allocation ratio.

Costs are grouped by date and billing currency. Missing or invalid user activity results in unallocated costs rather than lost expenditure.

Negative billing adjustments are preserved. The rounding remainder is assigned to the premium tier to preserve the total original cost.

### Final analytical model

`fct_unit_economics`

The model provides daily user counts, compute costs, database costs, allocation ratios, free and premium allocated costs, and unallocated costs.

The model grain is one row per date and billing currency. User counts must not be summed across currencies.

### Independent verification

From the repository root, run:

`python dbt_finops/verify_unit_economics.py`

The script verifies the eight SQL models and two permanent SQL validation tests using an in-memory DuckDB database.

It does not modify the original billing data or existing database.

### dbt integration

Use the existing dbt profile configuration. In an environment where dbt execution is approved, enter the `dbt_finops` directory and run:

`dbt seed --profiles-dir .`

`dbt run --profiles-dir . --select +fct_unit_economics`

`dbt test --profiles-dir . --select unit_economics_users_validation unit_economics_cost_reconciliation`

Full dbt runtime testing remains pending because Windows Application Control blocked the dbt executable during local development.

### Observed results

| Metric | Result |
|---|---:|
| Daily records | 31 |
| Compute cost | $384.043786 |
| Database cost | $153.147532 |
| Total shared cost | $537.191318 |
| Free user allocated cost | $426.641543 |
| Premium user allocated cost | $110.549775 |
| Unallocated cost | $0.000000 |
| Financial validation errors | 0 |
| Duplicate records | 0 |

### Limitations

Allocation is based on daily active user counts rather than measured infrastructure usage by individual customers. Consequently, the allocated costs are estimates.

The model covers Compute and Databases service categories, not all cloud expenditure.

The independent SQL verification script is not a replacement for full dbt runtime testing.

### Downstream integration

Member 3 can use `fct_unit_economics` to develop cost-per-user KPIs and analytical metrics.

Member 4 can connect the completed analytical views to the financial dashboard.