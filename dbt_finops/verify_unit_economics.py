"""Verify the FinOpsFlow Week 3 unit economics SQL pipeline.

Runs independent DuckDB checks without modifying the
existing project database or source billing files.
"""

import os
import re
from pathlib import Path

import duckdb


PROJECT_DIR = Path(__file__).resolve().parent

MODELS = [
    (
        "stg_focus_billing",
        "models/staging/stg_focus_billing.sql"
    ),
    (
        "stg_unit_economics_users",
        "models/staging/stg_unit_economics_users.sql"
    ),
    (
        "fct_daily_shared_cost",
        "models/marts/fct_daily_shared_cost.sql"
    ),
    (
        "fct_unit_economics_join",
        "models/marts/fct_unit_economics_join.sql"
    ),
    (
        "fct_user_allocation_ratios",
        "models/marts/fct_user_allocation_ratios.sql"
    ),
    (
        "fct_compute_cost_allocation",
        "models/marts/fct_compute_cost_allocation.sql"
    ),
    (
        "fct_database_cost_allocation",
        "models/marts/fct_database_cost_allocation.sql"
    ),
    (
        "fct_unit_economics",
        "models/marts/fct_unit_economics.sql"
    ),
]

TESTS = [
    "tests/unit_economics_users_validation.sql",
    "tests/unit_economics_cost_reconciliation.sql",
]


def load_sql(path):

    sql = Path(path).read_text(encoding="utf-8-sig")

    sql = re.sub(
        r"\{\{\s*config\(.*?\)\s*\}\}",
        "",
        sql
    )

    sql = re.sub(
        r"\{\{\s*ref\('([^']+)'\)\s*\}\}",
        r"\1",
        sql
    )

    if "{{" in sql or "{%" in sql:
        raise ValueError(
            f"Unsupported dbt expression in {path}"
        )

    return sql


def run_verification():

    os.chdir(PROJECT_DIR)

    con = duckdb.connect(":memory:")

    try:

        print("===== FINOPSFLOW WEEK 3 VERIFICATION =====")

        con.execute("""
            CREATE VIEW daily_active_users AS

            SELECT *
            FROM read_csv_auto(
                'seeds/daily_active_users.csv'
            )
        """)

        print("\n===== MODEL BUILD RESULTS =====")

        for name, path in MODELS:

            con.execute(
                f"CREATE VIEW {name} AS "
                + load_sql(path)
            )

            count = con.execute(
                f"SELECT COUNT(*) FROM {name}"
            ).fetchone()[0]

            print(f"{name}: {count} records")

        print("\n===== DATA QUALITY TESTS =====")

        for test in TESTS:

            result = con.execute(
                load_sql(test)
            ).fetchall()

            if result:

                raise AssertionError(
                    f"{test} failed: {result}"
                )

            print(f"{Path(test).name}: PASSED")

        ready = con.execute("""
            SELECT COUNT(*)
            FROM fct_unit_economics
            WHERE allocation_status = 'eligible'
        """).fetchone()[0]

        if ready == 0:
            raise AssertionError(
                "No eligible allocation records found"
            )

        print("\n===== FINAL UNIT ECONOMICS REPORT =====")

        summary = con.execute("""
            SELECT
                billing_currency,
                COUNT(*) AS total_records,
                SUM(compute_cost),
                SUM(database_cost),
                SUM(total_shared_cost),
                SUM(free_total_allocated_cost),
                SUM(premium_total_allocated_cost),
                SUM(total_allocated_cost),
                SUM(total_unallocated_cost)

            FROM fct_unit_economics

            GROUP BY billing_currency

            ORDER BY billing_currency
        """).fetchall()

        for row in summary:

            print(f"\nCurrency: {row[0]}")
            print(f"Daily records: {row[1]}")
            print(f"Compute cost: {row[2]}")
            print(f"Database cost: {row[3]}")
            print(f"Total shared cost: {row[4]}")
            print(f"Free user cost: {row[5]}")
            print(f"Premium user cost: {row[6]}")
            print(f"Total allocated cost: {row[7]}")
            print(f"Unallocated cost: {row[8]}")

        print(f"\nEligible allocation records: {ready}")

        print("Models verified:", len(MODELS))
        print("SQL tests passed:", len(TESTS))

        print(
            "\nAll Week 3 independent "
            "integration checks passed!"
        )

    finally:

        con.close()


if __name__ == "__main__":

    run_verification()
    