
import pytest
import pandas as pd
from decimal import Decimal
from src import olap


@pytest.fixture
def con(tmp_path, monkeypatch):

    monkeypatch.setattr(
        olap, "REPORT_FOLDER", tmp_path
    )

    connection = olap.connect_database()

    yield connection

    connection.close()


def test_database_connection(con):

    result = con.execute("SELECT 1").fetchone()

    assert result[0] == 1


def test_total_records(con):

    result = con.execute("""
        SELECT COUNT(*)
        FROM focus_billing
    """).fetchone()[0]

    assert result == 99303


def test_total_cost(con):

    result = con.execute("""
        SELECT ROUND(SUM(EffectiveCost), 2)
        FROM focus_billing
        WHERE BillingCurrency = 'USD'
    """).fetchone()[0]

    assert result == Decimal("871.54")


def test_provider_analysis(con):

    olap.provider_analysis(con)

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_provider_analysis.csv"
    )

    assert report["total_records"].sum() == 99303
    assert set(report["ProviderName"]) == {
        "AWS", "Microsoft"
    }


def test_slice_operation(con):

    olap.slice_analysis(con, "AWS")

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_slice_analysis.csv"
    )

    assert not report.empty
    assert (report["ProviderName"] == "AWS").all()
    assert report["total_records"].sum() == 94351


def test_dice_operation(con):

    olap.dice_analysis(con, "AWS", "Compute")

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_dice_analysis.csv"
    )

    assert not report.empty
    assert (report["ProviderName"] == "AWS").all()
    assert (report["ServiceCategory"] == "Compute").all()

    expected = con.execute("""
        SELECT COUNT(*)
        FROM focus_billing
        WHERE ProviderName = 'AWS'
          AND ServiceCategory = 'Compute'
    """).fetchone()[0]

    assert report["total_records"].sum() == expected


def test_rollup_operation(con):

    olap.rollup_analysis(con)

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_rollup_analysis.csv"
    )

    grand_total = report[
        (report["aggregation_level"] == "Grand Total")
        & (report["BillingCurrency"] == "USD")
    ]

    assert len(grand_total) == 1
    assert grand_total["total_records"].iloc[0] == 99303

    assert grand_total["total_cost"].iloc[0] == pytest.approx(
        871.54, abs=0.001
    )


def test_drilldown_operation(con):

    olap.drilldown_analysis(
        con, "AWS", "Amazon Elastic Compute Cloud"
    )

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_drilldown_analysis.csv"
    )

    assert not report.empty
    assert (report["ProviderName"] == "AWS").all()

    assert (
        report["ServiceName"] ==
        "Amazon Elastic Compute Cloud"
    ).all()

    assert report["total_records"].sum() == 53025


def test_financial_validation(con):

    olap.financial_validation(con)

    report = pd.read_csv(
        olap.REPORT_FOLDER /
        "olap_financial_validation.csv"
    )

    assert len(report) == 7
    assert (report["status"] == "PASS").all()
