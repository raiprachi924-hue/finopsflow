# FinOpsFlow (real data) - Module 1: FOCUS Ingestion, Cleaning and Validation Engine

Takes the real, anonymized FOCUS 1.0 sample billing data (AWS, Microsoft, Oracle, Google)
published by the FinOps Foundation, and produces a strictly typed, validated Parquet table
plus a data-quality report.

## Setup
    python -m venv venv
    venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
    pip install -r requirements.txt

## Run
    python -m scripts.download_data --size 100000   # optional: data/raw already contains the 100k and 1k samples
    python -m src.pipeline                           # clean + validate -> data/focus/, reports/
    python -m src.pipeline --lenient                 # keep rows with empty mandatory fields, flag them instead
    python -m pytest -q                              # tests
    python -m src.audit                              # DuckDB audit queries on the output

## Outputs
- data/focus/focus_clean.parquet       valid rows (typed to the FOCUS schema, x_QualityFlags for warnings)
- data/focus/focus_quarantine.parquet  rejected rows + x_RejectReasons
- reports/quality_report.md / .json    what was fixed, what failed, per provider, cost impact

## Layout
- src/focus_schema.py  FOCUS 1.0 columns, Arrow types, mandatory flags, allowed values
- src/ingest.py        streaming CSV/CSV.GZ reader with exact decimal and timestamp types
- src/clean.py         safe fixes only (whitespace, empty->null, spelling/case of allowed values)
- src/rules.py         validation rules (ERROR = quarantine, WARN = keep and flag)
- src/pipeline.py      orchestration, quarantine split, report writer
- src/audit.py         DuckDB queries for the mid-project review

## Data licence
Sample data: FinOps Foundation FOCUS-Sample-Data, CC BY 4.0
https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data


## Module 2 – OLAP Analytics Engine

The OLAP module provides multidimensional cloud cost
analysis using DuckDB and FOCUS billing data stored
in Parquet format.

### Technologies Used

- Python
- DuckDB
- Pandas
- Apache Parquet
- Pytest

### Analytical Features

1. Provider-wise cost analysis
2. Service-wise cost analysis
3. Monthly cost analysis
4. Category-wise cost analysis
5. Region-wise cost analysis
6. Account-wise cost analysis
7. Environment-wise cost analysis

### Core OLAP Operations

- Slice: Filter billing data by a single dimension.
- Dice: Filter billing data by multiple dimensions.
- Roll-up: Aggregate costs by month, quarter and year.
- Drill-down: Analyze costs from provider to service
  and individual resource groups.

### Additional Features

- Persistent DuckDB database
- Automated CSV report generation
- Query performance benchmarking
- Currency-wise financial reconciliation
- Negative cost investigation
- Automated integration tests

### How to Run

From the project root, with the virtual environment
activated, install the dependencies:

    pip install -r requirements.txt

Generate the cleaned billing dataset:

    python -m src.pipeline

Execute the OLAP module:

    python -m src.olap

Run OLAP test cases:

    python -m pytest tests/test_olap.py -v

Run all project test cases:

    python -m pytest -q

### Sample Dataset Results

| Metric | Result |
| --- | --- |
| Cleaned billing records | 99,303 |
| Cloud providers | AWS and Microsoft |
| AWS effective cost | $304.32 |
| Microsoft effective cost | $567.22 |
| Total effective cost | $871.54 |
| Analytical features | 11 |
| Financial reconciliation checks | 7 passed |
| OLAP test cases | 9 passed |
| Full project test cases | 18 passed |

### Generated Reports

The OLAP module generates 14 CSV reports inside
the reports directory, covering cost analytics,
OLAP operations, performance benchmarking and
financial validation.

### Limitations

- The current tests use sample dataset-specific values.
- Performance results depend on hardware and dataset size.
- Costs are aggregated separately by billing currency.
- Missing resource and region information depends on
  the source billing data.
