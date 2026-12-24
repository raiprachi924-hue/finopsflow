FinOpsFlow (real data)
Real, anonymized FOCUS 1.0 billing sample data (FinOps Foundation) -> cleaned Parquet -> DuckDB star schema -> FinOps SQL analysis -> performance tests.
- Module 1 (src/): ingestion, cleaning and validation of the raw FOCUS CSV into data/focus/ (unchanged).
- Module 2 (scripts/, sql/): Parquet conversion, DuckDB database, schema, analysis, benchmarks (this section).
Setup
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
Run
python -m scripts.run_pipeline              # everything below, in order (add --from-raw to re-run Module 1 first)
python -m pytest -q                         # 15 tests (Module 1 + database reconciliation against pyarrow)
Individual steps (each can be run alone, in this order):
Step	Command	Task
1	python -m scripts.convert_to_parquet	cleaned data -> data/parquet/*.parquet (schema enforced, zstd, read-back verified)
2	python -m scripts.create_database	creates database/finops.duckdb (rebuilt fresh, so reruns never duplicate)
3	python -m scripts.load_parquet	CREATE TABLE AS SELECT from Parquet, row counts validated
4	python -m scripts.create_tables	star schema + views from sql/schema.sql, referential-integrity check
5-8	python -m scripts.cost_analysis	runs all sql/*.sql, saves results to outputs/analysis/*.csv
9	python -m scripts.performance_test --runs 20	timings -> outputs/performance_results.csv


Paths are all relative to the repo (scripts/common.py). scripts/common.get_connection() is the reusable DuckDB connection.
Data facts (what the dataset actually is)
- Source: data/raw/focus_sample_100000.csv.gz, 100,000 rows. Module 1 kept 99,303 rows and quarantined 697 (reports/quality_report.md).
- After quarantine only AWS and Microsoft remain: every Google Cloud and Oracle row failed mandatory-field validation (e.g. empty ContractedCost). Quarantined rows are loaded as raw_focus_quarantine for audit and are never counted as spend.
- Period: charge dates 2024-09-01 to 2024-09-30 (one month), currency USD only. This is a small sample of anonymized data, so the amounts are small; they say nothing about real cloud bills.
Schema (sql/schema.sql) - only real FOCUS columns
Table	Contents
dim_provider	ProviderName, InvoiceIssuerName, PublisherName
dim_service	ProviderName, ServiceName, ServiceCategory
dim_region	RegionId, RegionName (missing -> label (not specified))
dim_charge	ChargeCategory, ChargeFrequency, PricingCategory
dim_date	calendar day (UTC) of ChargePeriodStart, year, month, day name
fact_cost	one row per charge line: EffectiveCost, BilledCost, ContractedCost, ListCost, ConsumedQuantity/Unit, PricingQuantity/Unit, resource/account ids, is_duplicate
v_cost / v_cost_dedup	fact joined to all dimensions / same without flagged duplicates
raw_focus_clean, raw_focus_quarantine	direct loads of the Parquet files


Definitions and decisions
- Cost column = EffectiveCost (amortized cost, net of credits/discounts; the standard FinOps spend measure). BilledCost, ContractedCost, ListCost are reported next to it. Currency = BillingCurrency (USD).
- NULLs: EffectiveCost has none after validation; queries still coalesce as a safeguard. Rows with empty mandatory costs were quarantined in Module 1.
- Credits and negatives are included (they are real FOCUS charges): AWS has 282 Credit lines totalling -1,189.00, so net spend is far below gross charges.
- Duplicates: 1,002 rows are exact copies (every column equal except the source row id) of another row. They are flagged, not deleted, because identical hourly lines can be legitimate in billing exports and the data cannot prove they are errors. Headline figures use all rows; the dedup sensitivity is shown beside them.
- Services: a service is ProviderName + ServiceName (82 services). Some are tagged with more than one ServiceCategory in the source (e.g. EC2 compute vs. EBS storage), so categories are listed, not used as a grouping key. Percentages are rounded per row, so listed values can differ from totals by a cent or two.
Results (EffectiveCost, USD, from outputs/analysis/)
Total cloud expenditure: 871.54  (gross charges 2,276.16, credits/negative adjustments -1,404.62; BilledCost 1,400.82; ListCost 1,441.50)
Excluding the 1,002 flagged duplicate rows: 866.97 (difference 4.58, 0.5%).
Provider	Expenditure	% of total	Charge lines
Microsoft	567.22	65.08	4,952
AWS	304.32	34.92	94,351


Service-wise (82 services; full list in outputs/analysis/service_expenditure.csv):
- Most expensive: AWS Amazon Elastic Compute Cloud, 214.00 (24.55%); then Microsoft Virtual Machines 168.24 (19.30%), Azure SQL Database 149.04 (17.10%), SQL Database 108.73 (12.48%), AWS Datadog 40.32 (4.63%).
- Lowest net: Microsoft Virtual Machine Scale Sets, -12.75 (-1.46%) - negative because credits/adjustments exceed charges. 7 services are net negative and 46 round to 0.00. The lowest strictly positive service is Microsoft Service Bus (about 0.000002).
- AWS net spend is low because credits offset most of it (AWS list cost 874.26 vs effective 304.32).
- Daily spend can be negative on days when credits post (e.g. 2024-09-12: -65.86). Monthly trend has a single month (2024-09: 871.54), so there is no multi-month trend in this sample.
Performance (outputs/performance_results.csv)
Environment of the recorded run: DuckDB 2.0.1, Python 3.12.3, Linux x86_64, 1 logical CPU, 99,303 fact rows, 17.6 MB database file. Method: one fresh connection per query, first run recorded separately, then 1 warm-up and 20 timed runs; results fully fetched; wall-clock milliseconds.
Query	Rows out	First run ms	Median ms	Min ms	Max ms
Total expenditure (aggregation)	1	6.33	4.24	4.08	4.55
Provider-wise (group)	2	7.62	5.10	4.21	7.17
Service-wise sorted (group + sort)	82	7.36	7.44	5.39	9.92
AWS Usage charges > 0 (filter)	1	5.12	3.77	2.84	7.37
Top regions, Usage only (filter + group + sort)	10	7.23	4.57	4.18	6.55
Daily trend	30	5.17	4.95	3.93	6.54
Monthly trend by provider	2	9.61	6.06	5.58	9.98
Service share within provider (window)	82	10.08	7.03	6.60	9.95
Spend per ResourceId, top 20 (high-cardinality group)	20	18.59	17.33	12.62	19.43
Top 100 charge lines (sort)	100	3.08	1.79	1.20	2.05
Spend by tag via JSON extract	3	30.49	22.35	16.67	27.09
Provider-wise straight on the Parquet file	2	3.88	2.72	2.52	3.82


What this does and does not show. All measured queries completed in roughly 1-30 ms on a single CPU core over about 99 thousand rows. This is consistent with DuckDB being a columnar, vectorized engine that reads only the columns a query needs, which suits aggregation-heavy FinOps queries. The dataset is small, so these numbers do not establish how DuckDB scales to millions or billions of rows, and no comparison against another database was run, so no claim of being faster than anything else is made. Timings vary by machine; rerun scripts.performance_test on yours.
Layout
data/raw/       raw sample CSVs            data/focus/    Module 1 output (cleaned + quarantine)
data/parquet/   Parquet used for DuckDB    database/      finops.duckdb
scripts/        Module 2 pipeline          sql/           all SQL (schema + analysis)
outputs/        analysis CSVs, performance_results.csv, run logs
src/, tests/    Module 1 engine and tests  reports/       data-quality report
Data licence
Sample data: FinOps Foundation FOCUS-Sample-Data, CC BY 4.0
https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data
Module 2 – OLAP Analytics Engine
The OLAP module provides multidimensional cloud cost
analysis using DuckDB and FOCUS billing data stored
in Parquet format.
Technologies Used
- Python
- DuckDB
- Pandas
- Apache Parquet
- Pytest
Analytical Features
1. Provider-wise cost analysis
2. Service-wise cost analysis
3. Monthly cost analysis
4. Category-wise cost analysis
5. Region-wise cost analysis
6. Account-wise cost analysis
7. Environment-wise cost analysis
Core OLAP Operations
- Slice: Filter billing data by a single dimension.
- Dice: Filter billing data by multiple dimensions.
- Roll-up: Aggregate costs by month, quarter and year.
- Drill-down: Analyze costs from provider to service
  and individual resource groups.
Additional Features
- Persistent DuckDB database
- Automated CSV report generation
- Query performance benchmarking
- Currency-wise financial reconciliation
- Negative cost investigation
- Automated integration tests
How to Run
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
Sample Dataset Results
Metric	Result
Cleaned billing records	99,303
Cloud providers	AWS and Microsoft
AWS effective cost	$304.32
Microsoft effective cost	$567.22
Total effective cost	$871.54
Analytical features	11
Financial reconciliation checks	7 passed
OLAP test cases	9 passed
Full project test cases	18 passed


Generated Reports
The OLAP module generates 14 CSV reports inside
the reports directory, covering cost analytics,
OLAP operations, performance benchmarking and
financial validation.
Limitations
- The current tests use sample dataset-specific values.
- Performance results depend on hardware and dataset size.
- Costs are aggregated separately by billing currency.
- Missing resource and region information depends on
  the source billing data.


  ## Provider Mapping (Member 1): AWS and Azure to FOCUS

Converts raw provider billing files into the FOCUS 1.0 schema used by Module 1.

| File | Purpose |
|---|---|
| `src/mappings/aws.py` | AWS CUR -> FOCUS (legacy CUR and CUR 2.0 column names) |
| `src/mappings/azure.py` | Azure cost details -> FOCUS (EA and MCA column names) |
| `src/mappings/common.py` | shared helpers: tolerant column lookup, Arrow conversion |
| `src/mappings/run.py` | map + validate + write Parquet from the command line |
| `src/mappings/docs.py` | generates `docs/aws_mapping.md` and `docs/azure_mapping.md` |
| `tests/test_mappings.py` | 23 tests on the sample files in `tests/fixtures/` |

Run:

    python -m src.mappings.run --provider aws   --input tests/fixtures/aws_cur_sample.csv
    python -m src.mappings.run --provider azure --input tests/fixtures/azure_cost_details_sample.csv
    python -m src.mappings.docs          # regenerate the mapping tables
    python -m pytest tests/test_mappings.py -v

Rows whose charge type is unknown are left empty and quarantined by the existing validation rules, never guessed.
See `docs/aws_mapping.md` and `docs/azure_mapping.md` for every column rule, the provider-specific cost fields and the assumptions still to confirm.

## Troubleshooting

- **`No module named pytest` (or pandas, duckdb):** the virtual environment is not active. Run `venv\Scripts\activate` and check that the prompt starts with `(venv)`, then `pip install -r requirements.txt`.
- **`dbt` crashes with a `mashumaro` error:** dbt does not work on Python 3.15. Create a separate environment with Python 3.12 or 3.13 (`py -3.12 -m venv C:\Users\<you>\venvs\dbt`) and install `dbt-duckdb` there.
- **`not a git repository`:** you are in the unzipped download folder. Run Git commands only inside the cloned repository folder.
- **`git push` returns 403:** Git is using the wrong saved GitHub login. Remove the `git:https://github.com` entry in Windows Credential Manager and sign in again.
- **Generated files show up in `git status`:** files in `data/mapped/` are produced by the mapping command and are ignored through `.gitignore`. Do not commit them.