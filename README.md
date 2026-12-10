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
