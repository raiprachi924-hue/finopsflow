
from pathlib import Path
import duckdb
import time

# Project folders
ROOT = Path(__file__).resolve().parent.parent

PARQUET_FILE = ROOT / "data" / "focus" / "focus_clean.parquet"

DB_FOLDER = ROOT / "database"
DB_FILE = DB_FOLDER / "finops.duckdb"

REPORT_FOLDER = ROOT / "reports"

# Create required folders
DB_FOLDER.mkdir(exist_ok=True)
REPORT_FOLDER.mkdir(exist_ok=True)


# Connect DuckDB to cleaned FOCUS data
def connect_database():

    if not PARQUET_FILE.exists():
        raise FileNotFoundError(
            "Cleaned data not found. Run python -m src.pipeline first."
        )

    con = duckdb.connect(str(DB_FILE))

    parquet_path = str(PARQUET_FILE).replace("'", "''")

    con.execute(f"""
        CREATE OR REPLACE VIEW focus_billing AS
        SELECT *
        FROM read_parquet('{parquet_path}')
    """)

    return con


# Test database connection
def test_connection():

    con = connect_database()

    try:
        result = con.execute("""
            SELECT COUNT(*)
            FROM focus_billing
        """).fetchone()[0]

        print("DuckDB connection successful!")
        print("Total cleaned records:", result)

        print("\nAvailable columns:")

        columns = con.execute("""
            DESCRIBE focus_billing
        """).df()

        print(columns.to_string(index=False))

    finally:
        con.close()


def provider_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost
        FROM focus_billing
        GROUP BY ProviderName, BillingCurrency
        ORDER BY total_cost DESC
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== PROVIDER-WISE COST ANALYSIS =====")
    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_provider_analysis.csv",
        index=False
    )

    print("\nProvider report saved successfully!")


def service_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            ServiceName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            ProviderName,
            ServiceName,
            BillingCurrency

        ORDER BY total_cost DESC

        LIMIT 10
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== TOP 10 EXPENSIVE CLOUD SERVICES =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_service_analysis.csv",
        index=False
    )

    print("\nService report saved successfully!")


def monthly_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            BillingCurrency,
            DATE_TRUNC('month', ChargePeriodStart) AS month,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            ProviderName,
            BillingCurrency,
            month

        ORDER BY
            month,
            ProviderName
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== MONTHLY CLOUD COST ANALYSIS =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_monthly_analysis.csv",
        index=False
    )

    print("\nMonthly report saved successfully!")


def category_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ServiceCategory,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            ServiceCategory,
            BillingCurrency

        ORDER BY total_cost DESC
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== CATEGORY-WISE COST ANALYSIS =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_category_analysis.csv",
        index=False
    )

    print("\nCategory report saved successfully!")


def region_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            RegionName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            ProviderName,
            RegionName,
            BillingCurrency

        ORDER BY total_cost DESC
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== REGION-WISE COST ANALYSIS =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_region_analysis.csv",
        index=False
    )

    print("\nRegion report saved successfully!")


def account_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            SubAccountId,
            SubAccountName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            ProviderName,
            SubAccountId,
            SubAccountName,
            BillingCurrency

        ORDER BY total_cost DESC
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== ACCOUNT-WISE COST ANALYSIS =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_account_analysis.csv",
        index=False
    )

    print("\nAccount report saved successfully!")


def environment_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            COALESCE(
                JSON_EXTRACT_STRING(
                    TRY_CAST(Tags AS JSON),
                    '$.environment'
                ),
                'Untagged'
            ) AS environment,

            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        GROUP BY
            environment,
            BillingCurrency

        ORDER BY total_cost DESC
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== ENVIRONMENT-WISE COST ANALYSIS =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_environment_analysis.csv",
        index=False
    )

    print("\nEnvironment report saved successfully!")

def slice_analysis(con, provider="AWS"):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            ServiceName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        WHERE ProviderName = ?

        GROUP BY
            ProviderName,
            ServiceName,
            BillingCurrency

        ORDER BY total_cost DESC
    """, [provider]).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== OLAP SLICE OPERATION =====")

    print("Selected provider:", provider)

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_slice_analysis.csv",
        index=False
    )

    print("\nSlice report saved successfully!")


def dice_analysis(con, provider="AWS", category="Compute"):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            ServiceCategory,
            ServiceName,
            RegionName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        WHERE ProviderName = ?
          AND ServiceCategory = ?

        GROUP BY
            ProviderName,
            ServiceCategory,
            ServiceName,
            RegionName,
            BillingCurrency

        ORDER BY total_cost DESC
    """, [provider, category]).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== OLAP DICE OPERATION =====")

    print("Selected provider:", provider)
    print("Selected category:", category)

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_dice_analysis.csv",
        index=False
    )

    print("\nDice report saved successfully!")



def rollup_analysis(con):

    start_time = time.perf_counter()

    result = con.execute("""
        WITH billing_data AS (
            SELECT
                BillingCurrency,
                YEAR(ChargePeriodStart) AS year,
                QUARTER(ChargePeriodStart) AS quarter,
                MONTH(ChargePeriodStart) AS month,
                EffectiveCost
            FROM focus_billing
        )

        SELECT
            BillingCurrency,
            year,
            quarter,
            month,

            CASE
                WHEN GROUPING(year) = 1 THEN 'Grand Total'
                WHEN GROUPING(quarter) = 1 THEN 'Yearly'
                WHEN GROUPING(month) = 1 THEN 'Quarterly'
                ELSE 'Monthly'
            END AS aggregation_level,

            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM billing_data

        GROUP BY
            BillingCurrency,
            ROLLUP(year, quarter, month)

        ORDER BY
            BillingCurrency,
            year,
            quarter,
            month
    """).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== OLAP ROLL-UP OPERATION =====")

    print(result.to_string(index=False))

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_rollup_analysis.csv",
        index=False
    )

    print("\nRoll-up report saved successfully!")



def drilldown_analysis(
    con,
    provider="AWS",
    service="Amazon Elastic Compute Cloud"
):

    start_time = time.perf_counter()

    result = con.execute("""
        SELECT
            ProviderName,
            ServiceName,
            ResourceId,
            ResourceName,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS total_cost

        FROM focus_billing

        WHERE ProviderName = ?
          AND ServiceName = ?

        GROUP BY
            ProviderName,
            ServiceName,
            ResourceId,
            ResourceName,
            BillingCurrency

        ORDER BY BillingCurrency, total_cost DESC
    """, [provider, service]).df()

    execution_time = time.perf_counter() - start_time

    print("\n===== OLAP DRILL-DOWN OPERATION =====")

    print("Selected provider:", provider)
    print("Selected service:", service)

    print("\nTop 10 resource groups:")
    print(result.head(10).to_string(index=False))

    print("\nTotal resource groups:", len(result))
    print("Total billing records:", result["total_records"].sum())

    print(f"\nExecution time: {execution_time:.6f} seconds")

    result.to_csv(
        REPORT_FOLDER / "olap_drilldown_analysis.csv",
        index=False
    )

    print("\nDrill-down report saved successfully!")


def performance_benchmark(con):

    queries = {
        "Provider Analysis": """
            SELECT ProviderName, BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            GROUP BY ProviderName, BillingCurrency
        """,

        "Service Analysis": """
            SELECT ServiceName, BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            GROUP BY ServiceName, BillingCurrency
        """,

        "Monthly Analysis": """
            SELECT DATE_TRUNC('month', ChargePeriodStart),
                   BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            GROUP BY 1, 2
        """,

        "Slice Operation": """
            SELECT ServiceName, BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            WHERE ProviderName = 'AWS'
            GROUP BY ServiceName, BillingCurrency
        """,

        "Dice Operation": """
            SELECT ServiceName, RegionName,
                   BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            WHERE ProviderName = 'AWS'
              AND ServiceCategory = 'Compute'
            GROUP BY ServiceName, RegionName,
                     BillingCurrency
        """,

        "Roll-up Operation": """
            SELECT BillingCurrency,
                   YEAR(ChargePeriodStart),
                   QUARTER(ChargePeriodStart),
                   MONTH(ChargePeriodStart),
                   SUM(EffectiveCost)
            FROM focus_billing
            GROUP BY BillingCurrency,
                ROLLUP(
                    YEAR(ChargePeriodStart),
                    QUARTER(ChargePeriodStart),
                    MONTH(ChargePeriodStart)
                )
        """,

        "Drill-down Operation": """
            SELECT ResourceId, ResourceName,
                   BillingCurrency,
                   SUM(EffectiveCost)
            FROM focus_billing
            WHERE ProviderName = 'AWS'
              AND ServiceName = 'Amazon Elastic Compute Cloud'
            GROUP BY ResourceId, ResourceName,
                     BillingCurrency
        """
    }

    benchmark_results = []

    print("\n===== OLAP PERFORMANCE BENCHMARK =====")

    for query_name, query in queries.items():

        execution_times = []

        # Warm-up execution
        con.execute(query).fetchall()

        # Execute each query five times
        for _ in range(5):

            start_time = time.perf_counter()

            rows = con.execute(query).fetchall()

            elapsed = time.perf_counter() - start_time

            execution_times.append(elapsed * 1000)

        benchmark_results.append({
            "query_name": query_name,
            "runs": 5,
            "result_rows": len(rows),
            "min_time_ms": round(min(execution_times), 3),
            "max_time_ms": round(max(execution_times), 3),
            "avg_time_ms": round(
                sum(execution_times) / 5, 3
            )
        })

    import pandas as pd

    result = pd.DataFrame(benchmark_results)

    print(result.to_string(index=False))

    result.to_csv(
        REPORT_FOLDER / "olap_performance_benchmark.csv",
        index=False
    )

    print("\nPerformance benchmark saved successfully!")

def financial_validation(con):

    print("\n===== FINANCIAL DATA VALIDATION =====")

    dimensions = {
        "Provider": "ProviderName",
        "Service": "ProviderName, ServiceName",
        "Category": "ServiceCategory",
        "Region": "ProviderName, RegionName",
        "Account": "ProviderName, SubAccountId",
        "Monthly": "DATE_TRUNC('month', ChargePeriodStart)",
        "Environment": """
            COALESCE(
                JSON_EXTRACT_STRING(
                    TRY_CAST(Tags AS JSON),
                    '$.environment'
                ),
                'Untagged'
            )
        """
    }

    baseline = con.execute("""
        SELECT
            BillingCurrency,
            COUNT(*) AS total_records,
            SUM(EffectiveCost) AS total_cost
        FROM focus_billing
        GROUP BY BillingCurrency
        ORDER BY BillingCurrency
    """).fetchall()

    validation_results = []

    for name, dimension in dimensions.items():

        grouped = con.execute(f"""
            SELECT
                BillingCurrency,
                SUM(record_count),
                SUM(group_cost)
            FROM (
                SELECT
                    BillingCurrency,
                    {dimension},
                    COUNT(*) AS record_count,
                    SUM(EffectiveCost) AS group_cost
                FROM focus_billing
                GROUP BY BillingCurrency, {dimension}
            ) AS grouped_data
            GROUP BY BillingCurrency
            ORDER BY BillingCurrency
        """).fetchall()

        status = "PASS" if grouped == baseline else "FAIL"

        validation_results.append({
            "validation": name + " reconciliation",
            "status": status
        })

    import pandas as pd

    result = pd.DataFrame(validation_results)

    print(result.to_string(index=False))

    passed = (result["status"] == "PASS").sum()

    print(f"\nValidation checks passed: {passed}/{len(result)}")

    result.to_csv(
        REPORT_FOLDER / "olap_financial_validation.csv",
        index=False
    )

    print("\n===== NEGATIVE COST INVESTIGATION =====")

    negative_costs = con.execute("""
        SELECT
            ProviderName,
            ChargeCategory,
            ChargeClass,
            BillingCurrency,
            COUNT(*) AS total_records,
            ROUND(SUM(EffectiveCost), 2) AS negative_cost
        FROM focus_billing
        WHERE EffectiveCost < 0
        GROUP BY
            ProviderName,
            ChargeCategory,
            ChargeClass,
            BillingCurrency
        ORDER BY BillingCurrency, negative_cost
    """).df()

    print(negative_costs.to_string(index=False))

    negative_costs.to_csv(
        REPORT_FOLDER / "olap_negative_cost_analysis.csv",
        index=False
    )

    print("\nFinancial validation reports saved successfully!")



def run_olap():

    con = connect_database()

    try:
        print("FINOPSFLOW OLAP ANALYTICS")

        provider_analysis(con)
        service_analysis(con)
        monthly_analysis(con)
        category_analysis(con)
        region_analysis(con)
        account_analysis(con)
        environment_analysis(con)

        slice_analysis(con, "AWS")
        dice_analysis(con, "AWS", "Compute")
        rollup_analysis(con)

        drilldown_analysis(
            con, "AWS", "Amazon Elastic Compute Cloud"
        )

        performance_benchmark(con)
        financial_validation(con)

    finally:
        con.close()


if __name__ == "__main__":
    run_olap()
