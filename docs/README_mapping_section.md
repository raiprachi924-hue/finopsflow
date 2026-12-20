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
