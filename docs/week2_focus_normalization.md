# FinOpsFlow - Week 2 Implementation

## Contributor

- Name: Vedhika Reddy
- GitHub: vedhika-reddy
- Module: FOCUS Normalization and Validation

## Objective

Normalize AWS, Azure and existing FOCUS billing data into
a common Parquet format for DuckDB and multi-cloud analytics.

## Implemented Features

1. Automatic cloud provider detection.
2. AWS cost normalization.
3. Azure cost normalization.
4. ISO currency and UTC timestamp validation.
5. Strict FOCUS schema and conditional validation.
6. Invalid record quarantine and source traceability.
7. Large dataset batch processing.
8. Unified multi-cloud Parquet generation.
9. Financial cost reconciliation and integration testing.
10. Documentation and final verification.

## Technologies Used

- Python
- Pandas
- Apache Arrow
- DuckDB
- Parquet
- Pytest
- Pycountry
- FOCUS 1.0

## Testing Results

- Initial tests: 47
- Final passing tests: 151
- New tests contributed: 104
- Normal validation rules: 30
- Strict validation rules: 44

Run tests:

    python -m pytest -q

## Batch Processing Results

- Records processed: 100,000
- Batch size: 10,000
- Batches processed: 10
- Valid records: 99,315
- Quarantined records: 685
- Validation mode: Normal

## Run the Unified Pipeline

    python -m src.unified_pipeline --inputs tests/fixtures/aws_cur_sample.csv tests/fixtures/azure_cost_details_sample.csv --out-dir data/unified/week2

## Generated Outputs

- unified_focus.parquet
- unified_quarantine.parquet
- unified_quarantine_details.parquet
- unified_report.json
- cost_reconciliation.json

## Known Limitations

- Full FOCUS 1.0 compliance has not been established.
- Full unused AWS commitment cost allocation is pending.
- Combining complementary Azure actual and amortized
  datasets requires additional work.
- Sample cost reconciliation has incomplete groups.
- Overlapping billing exports require separate verification.
- Million-row performance has not yet been benchmarked.

## Conclusion

The Week 2 implementation provides multi-cloud cost
normalization, optional strict validation, enhanced quarantine,
batch processing, unified Parquet output and financial
reconciliation for the FinOpsFlow analytics pipeline.