# FinOpsFlow — Member 3: dbt + DuckDB OLAP

This is an **isolated dbt implementation** for Member 3. It adds a standalone
`dbt_finops/` project and deliberately does not edit the existing `src/`,
`scripts/`, `sql/`, `tests/`, root `README.md`, or the existing
`database/finops.duckdb`.

## What it builds

| Model | Grain | Output |
|---|---|---|
| `stg_focus_billing` | One cleaned FOCUS charge line | Standardized dates, costs, account and service category |
| `fct_daily_cost` | Charge date + currency | Daily cost, charge-line count, average line cost |
| `agg_account_cost` | Billing account + currency | Account cost, active days, charge-line count |
| `agg_service_category_cost` | Service category + currency | Category cost, distinct accounts, charge-line count |

The primary measure is `EffectiveCost`, matching the existing FinOpsFlow
definition. Currency remains a grouping dimension; amounts are never summed
across currencies.

## Setup

Run from the repository root:

```bash
python -m pip install "dbt-duckdb>=1.9,<2"
cp dbt_finops/profiles.yml.example dbt_finops/profiles.yml
```

Then run dbt from the project directory:

```bash
cd dbt_finops
dbt debug --profiles-dir .
dbt run --profiles-dir .
dbt test --profiles-dir .
dbt docs generate --profiles-dir .
```

The source Parquet path is `../data/parquet/focus_clean.parquet`. The dbt
profile writes to `../database/finops_member3.duckdb`, a **separate database**
so the existing `database/finops.duckdb` is not touched. The profile file is
local configuration and should not be committed.

## Analytical tables

After a successful `dbt run`, the separate DuckDB database contains:

- `main.fct_daily_cost`
- `main.agg_account_cost`
- `main.agg_service_category_cost`

The staging view is `main.stg_focus_billing`.

## Tests

The project includes dbt schema tests for required fields and unique charge-line
IDs, plus singular SQL tests that verify:
- each aggregation reconciles its row counts and effective-cost totals to staging;
- each aggregate respects its declared dimensional grain.

The reconciliation tolerance is one cent per currency to account for the
two-decimal presentation of aggregate outputs.

## Scope and non-destructive guarantee

Only files inside `dbt_finops/` belong to this contribution. Existing project
files and the original DuckDB database are not changed. No existing pipeline
command is replaced or redirected.


## Quick start

1. Go into the `dbt_finops` folder and copy `profiles.yml.example` to `profiles.yml`
2. `dbt seed --profiles-dir .` loads the daily active users data
3. `dbt run --profiles-dir .` builds the models
4. `dbt test --profiles-dir .` runs all the data tests, and all of them should pass

Use a Python 3.12 or 3.13 environment for dbt. dbt does not work on Python 3.15.


## Week 3 notes (Member 1)

- Added the synthetic daily active users seed (`seeds/daily_active_users.csv`, 62 rows)
- The seed covers 2024-09-01 to 2024-10-01 because the billing sample has charges on 1 October
- Members 2 and 4 can join on `activity_date` using `{{ ref('daily_active_users') }}`
- Known limit: the user counts are made up and not measured, so cost per user is for demonstration only