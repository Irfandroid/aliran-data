"""Integration checks against a live PostgreSQL instance.

Run after `aliran run` with DATABASE_URL pointing at the warehouse.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import psycopg
import pytest

DATABASE_URL = os.environ.get("DATABASE_URL")
PAYLOAD = Path(__file__).resolve().parents[1] / "docs" / "data" / "aliran-data.json"

pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def connection():
    with psycopg.connect(DATABASE_URL) as conn:
        yield conn


def test_fact_rows_match_classification(connection):
    sales = connection.execute("SELECT count(*) FROM warehouse.fact_sales").fetchone()[0]
    returns = connection.execute("SELECT count(*) FROM warehouse.fact_returns").fetchone()[0]
    staging_sales = connection.execute(
        "SELECT count(*) FROM staging.raw_sales WHERE is_sale"
    ).fetchone()[0]
    staging_returns = connection.execute(
        "SELECT count(*) FROM staging.raw_sales WHERE is_return"
    ).fetchone()[0]
    assert sales == staging_sales
    assert returns == staging_returns
    assert sales > 500_000


def test_revenue_reconciles_between_sources(connection):
    staging_total = connection.execute(
        "SELECT round(sum(quantity * unit_price), 2) FROM staging.raw_sales WHERE is_sale"
    ).fetchone()[0]
    fact_total = connection.execute("SELECT round(sum(revenue), 2) FROM warehouse.fact_sales").fetchone()[0]
    assert staging_total == fact_total


def test_quality_checks_all_pass(connection):
    from aliran.quality import run_checks

    checks = run_checks(connection)
    failed = [check["name"] for check in checks if not check["passed"]]
    assert failed == []
    assert len(checks) >= 10


def test_dashboard_payload_matches_warehouse(connection):
    payload = json.loads(PAYLOAD.read_text(encoding="utf-8"))
    gross = connection.execute(
        "SELECT round(sum(quantity * unit_price), 2) FROM warehouse.fact_sales"
    ).fetchone()[0]
    orders = connection.execute("SELECT count(DISTINCT invoice_no) FROM warehouse.fact_sales").fetchone()[0]
    assert payload["kpis"]["gross_sales"] == float(gross)
    assert payload["kpis"]["orders"] == orders
    assert payload["pipeline"]["checks_passed"] == payload["pipeline"]["checks_total"]
    assert len(payload["monthly"]) == 13
    assert len(payload["cohorts"]["rows"]) >= 10
    assert len(payload["rfm"]) >= 4
