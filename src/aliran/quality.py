"""SQL assertions that gate the warehouse before metrics are exported."""

from __future__ import annotations

import psycopg

CHECKS: list[dict[str, str]] = [
    {
        "name": "staging_has_rows",
        "description": "Raw staging table is not empty.",
        "sql": "SELECT CASE WHEN count(*) = 0 THEN 1 ELSE 0 END FROM staging.raw_sales",
    },
    {
        "name": "fact_sale_keys_unique",
        "description": "No duplicate (invoice_no, line_no) in fact_sales.",
        "sql": """
            SELECT count(*) FROM (
                SELECT invoice_no, line_no FROM warehouse.fact_sales
                GROUP BY invoice_no, line_no HAVING count(*) > 1
            ) duplicates
        """,
    },
    {
        "name": "return_keys_unique",
        "description": "No duplicate (invoice_no, line_no) in fact_returns.",
        "sql": """
            SELECT count(*) FROM (
                SELECT invoice_no, line_no FROM warehouse.fact_returns
                GROUP BY invoice_no, line_no HAVING count(*) > 1
            ) duplicates
        """,
    },
    {
        "name": "sales_quantity_positive",
        "description": "Every sales line has quantity greater than zero.",
        "sql": "SELECT count(*) FROM warehouse.fact_sales WHERE quantity <= 0",
    },
    {
        "name": "sales_price_non_negative",
        "description": "Every sales line has a non-negative unit price.",
        "sql": "SELECT count(*) FROM warehouse.fact_sales WHERE unit_price < 0",
    },
    {
        "name": "sales_revenue_reconciles",
        "description": "Revenue equals rounded quantity times unit price on every line.",
        "sql": """
            SELECT count(*) FROM warehouse.fact_sales
            WHERE revenue <> round(quantity * unit_price, 2)
        """,
    },
    {
        "name": "dates_resolve",
        "description": "Every fact row joins to dim_date.",
        "sql": """
            SELECT count(*) FROM (
                SELECT date_key FROM warehouse.fact_sales
                UNION ALL
                SELECT date_key FROM warehouse.fact_returns
            ) facts
            LEFT JOIN warehouse.dim_date d ON d.date_key = facts.date_key
            WHERE d.date_key IS NULL
        """,
    },
    {
        "name": "customers_resolve",
        "description": "Every fact row joins to dim_customer.",
        "sql": """
            SELECT count(*) FROM (
                SELECT customer_key FROM warehouse.fact_sales
                UNION ALL
                SELECT customer_key FROM warehouse.fact_returns
            ) facts
            LEFT JOIN warehouse.dim_customer c ON c.customer_key = facts.customer_key
            WHERE c.customer_key IS NULL
        """,
    },
    {
        "name": "products_resolve",
        "description": "Every fact row joins to dim_product.",
        "sql": """
            SELECT count(*) FROM (
                SELECT stock_code FROM warehouse.fact_sales
                UNION ALL
                SELECT stock_code FROM warehouse.fact_returns
            ) facts
            LEFT JOIN warehouse.dim_product p ON p.stock_code = facts.stock_code
            WHERE p.stock_code IS NULL
        """,
    },
    {
        "name": "sales_rows_match_staging",
        "description": "fact_sales row count equals classified sales rows in staging.",
        "sql": """
            SELECT abs(
                (SELECT count(*) FROM warehouse.fact_sales)
                - (SELECT count(*) FROM staging.raw_sales WHERE is_sale)
            )
        """,
    },
    {
        "name": "return_rows_match_staging",
        "description": "fact_returns row count equals classified return rows in staging.",
        "sql": """
            SELECT abs(
                (SELECT count(*) FROM warehouse.fact_returns)
                - (SELECT count(*) FROM staging.raw_sales WHERE is_return)
            )
        """,
    },
    {
        "name": "date_range_plausible",
        "description": "Fact dates fall between 2010-01-01 and 2030-01-01.",
        "sql": """
            SELECT count(*) FROM warehouse.fact_sales
            WHERE date_key < 20100101 OR date_key > 20300101
        """,
    },
]


def _violations(connection: psycopg.Connection, sql: str) -> int:
    row = connection.execute(sql).fetchone()
    if row is None:
        return 0
    return int(row[0] or 0)


def run_checks(connection: psycopg.Connection) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for check in CHECKS:
        violations = _violations(connection, check["sql"])
        results.append(
            {
                "name": check["name"],
                "description": check["description"],
                "violations": violations,
                "passed": violations == 0,
            }
        )
    return results
