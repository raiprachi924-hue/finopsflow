"""Checks the DuckDB layer against figures computed independently with pyarrow (run the pipeline first)."""
import pytest, pyarrow.compute as pc, pyarrow.parquet as pq
from scripts.common import DB_PATH, PARQUET_DIR, get_connection

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run python -m scripts.run_pipeline first")


@pytest.fixture(scope="module")
def con():
    c = get_connection(read_only=True); yield c; c.close()


@pytest.fixture(scope="module")
def clean():
    return pq.read_table(PARQUET_DIR / "focus_clean.parquet")


def test_row_counts(con, clean):
    assert con.execute("select count(*) from raw_focus_clean").fetchone()[0] == clean.num_rows
    assert con.execute("select count(*) from fact_cost").fetchone()[0] == clean.num_rows


def test_total_matches_pyarrow(con, clean):
    expected = pc.sum(clean["EffectiveCost"]).as_py()
    got = con.execute("select sum(EffectiveCost) from v_cost").fetchone()[0]
    assert got == expected                       # exact decimal arithmetic on both sides


def test_provider_and_service_totals_reconcile(con):
    total = con.execute("select sum(EffectiveCost) from v_cost").fetchone()[0]
    assert con.execute("select sum(c) from (select sum(EffectiveCost) c from v_cost group by ProviderName)").fetchone()[0] == total
    assert con.execute("select sum(c) from (select sum(EffectiveCost) c from v_cost group by ProviderName, ServiceName)").fetchone()[0] == total


def test_percentages_sum_to_100(con):
    s = con.execute("select sum(p) from (select 100*sum(EffectiveCost)/sum(sum(EffectiveCost)) over () p from v_cost group by ProviderName)").fetchone()[0]
    assert abs(float(s) - 100) < 1e-6


def test_no_null_costs_or_mixed_currency(con):
    assert con.execute("select count(*) from v_cost where EffectiveCost is null").fetchone()[0] == 0
    assert con.execute("select count(distinct BillingCurrency) from v_cost").fetchone()[0] == 1


def test_quarantine_not_in_fact(con):
    assert con.execute("select count(*) from fact_cost f join raw_focus_quarantine q on q.x_SourceRowId=f.cost_line_id").fetchone()[0] == 0
