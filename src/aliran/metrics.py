"""Dashboard metric queries and result shaping."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _one(connection: psycopg.Connection, sql: str) -> dict[str, Any]:
    cursor = connection.execute(sql)
    row = cursor.fetchone()
    columns = [description.name for description in cursor.description]
    return {column: _plain(value) for column, value in zip(columns, row)}


def _many(connection: psycopg.Connection, sql: str) -> list[dict[str, Any]]:
    cursor = connection.execute(sql)
    columns = [description.name for description in cursor.description]
    return [
        {column: _plain(value) for column, value in zip(columns, row)}
        for row in cursor.fetchall()
    ]


def table_rows(connection: psycopg.Connection) -> list[dict[str, Any]]:
    return _many(
        connection,
        """
        SELECT 'staging.raw_sales' AS table_name, count(*) AS rows FROM staging.raw_sales
        UNION ALL SELECT 'warehouse.fact_sales', count(*) FROM warehouse.fact_sales
        UNION ALL SELECT 'warehouse.fact_returns', count(*) FROM warehouse.fact_returns
        UNION ALL SELECT 'warehouse.dim_customer', count(*) FROM warehouse.dim_customer
        UNION ALL SELECT 'warehouse.dim_product', count(*) FROM warehouse.dim_product
        UNION ALL SELECT 'warehouse.dim_date', count(*) FROM warehouse.dim_date
        """,
    )


def collect(connection: psycopg.Connection) -> dict[str, Any]:
    kpis = _one(
        connection,
        """
        SELECT
            (SELECT coalesce(sum(quantity * unit_price), 0) FROM warehouse.fact_sales) AS gross_sales,
            (SELECT coalesce(sum(return_value), 0) FROM warehouse.fact_returns) AS returns_value,
            (SELECT count(DISTINCT invoice_no) FROM warehouse.fact_sales) AS orders,
            (SELECT count(DISTINCT customer_key) FROM warehouse.fact_sales
                WHERE customer_key <> -1) AS customers,
            (SELECT count(*) FROM warehouse.fact_sales) AS line_items,
            (SELECT count(DISTINCT stock_code) FROM warehouse.fact_sales) AS products,
            (SELECT count(DISTINCT c.country) FROM warehouse.fact_sales s
                JOIN warehouse.dim_customer c USING (customer_key)) AS countries,
            (SELECT min(d.full_date) FROM warehouse.fact_sales s
                JOIN warehouse.dim_date d USING (date_key)) AS first_sale_date,
            (SELECT max(d.full_date) FROM warehouse.fact_sales s
                JOIN warehouse.dim_date d USING (date_key)) AS last_sale_date
        """,
    )
    gross = float(kpis["gross_sales"])
    returns = float(kpis["returns_value"])
    net = gross - returns
    orders = int(kpis["orders"])
    kpis["net_revenue"] = round(net, 2)
    kpis["aov"] = round(net / orders, 2) if orders else 0.0
    kpis["return_rate_pct"] = round((returns / gross) * 100, 2) if gross else 0.0
    kpis["gross_sales"] = round(gross, 2)
    kpis["returns_value"] = round(returns, 2)

    monthly = _many(
        connection,
        """
        WITH sales AS (
            SELECT d.year_month,
                   sum(s.quantity * s.unit_price) AS gross_sales,
                   count(DISTINCT s.invoice_no) AS orders,
                   count(DISTINCT s.customer_key) FILTER (WHERE s.customer_key <> -1) AS customers
            FROM warehouse.fact_sales s
            JOIN warehouse.dim_date d USING (date_key)
            GROUP BY d.year_month
        ),
        returns AS (
            SELECT d.year_month, sum(r.return_value) AS returns_value
            FROM warehouse.fact_returns r
            JOIN warehouse.dim_date d USING (date_key)
            GROUP BY d.year_month
        )
        SELECT s.year_month,
               round(s.gross_sales, 2) AS gross_sales,
               round(coalesce(r.returns_value, 0), 2) AS returns_value,
               round(s.gross_sales - coalesce(r.returns_value, 0), 2) AS net_revenue,
               s.orders,
               s.customers,
               round((s.gross_sales - coalesce(r.returns_value, 0)) / NULLIF(s.orders, 0), 2) AS aov
        FROM sales s
        LEFT JOIN returns r USING (year_month)
        ORDER BY s.year_month
        """,
    )

    top_countries = _many(
        connection,
        """
        SELECT c.country,
               round(sum(s.quantity * s.unit_price), 2) AS revenue,
               count(DISTINCT s.invoice_no) AS orders,
               count(DISTINCT s.customer_key) AS customers
        FROM warehouse.fact_sales s
        JOIN warehouse.dim_customer c USING (customer_key)
        WHERE NOT c.is_guest
        GROUP BY c.country
        ORDER BY revenue DESC
        LIMIT 10
        """,
    )
    country_total = connection.execute(
        """
        SELECT coalesce(sum(s.quantity * s.unit_price), 0)
        FROM warehouse.fact_sales s
        JOIN warehouse.dim_customer c USING (customer_key)
        WHERE NOT c.is_guest
        """
    ).fetchone()[0]
    for row in top_countries:
        row["share_pct"] = round(row["revenue"] / float(country_total) * 100, 1) if country_total else 0.0

    top_products = _many(
        connection,
        """
        WITH sales AS (
            SELECT stock_code,
                   sum(quantity * unit_price) AS revenue,
                   sum(quantity) AS units,
                   count(DISTINCT invoice_no) AS orders
            FROM warehouse.fact_sales
            GROUP BY stock_code
        ),
        returns AS (
            SELECT stock_code, sum(return_value) AS returns_value
            FROM warehouse.fact_returns
            GROUP BY stock_code
        )
        SELECT s.stock_code,
               coalesce(p.description, '') AS description,
               round(s.revenue, 2) AS gross_revenue,
               round(coalesce(r.returns_value, 0), 2) AS returns_value,
               round(s.revenue - coalesce(r.returns_value, 0), 2) AS net_revenue,
               s.units,
               s.orders
        FROM sales s
        LEFT JOIN returns r USING (stock_code)
        LEFT JOIN warehouse.dim_product p USING (stock_code)
        ORDER BY net_revenue DESC
        LIMIT 10
        """,
    )

    rfm = _many(
        connection,
        """
        WITH customer_agg AS (
            SELECT s.customer_key,
                   (SELECT max(d2.full_date) FROM warehouse.fact_sales s2
                      JOIN warehouse.dim_date d2 USING (date_key)) - max(d.full_date) AS recency_days,
                   count(DISTINCT s.invoice_no) AS frequency,
                   sum(s.quantity * s.unit_price) AS monetary
            FROM warehouse.fact_sales s
            JOIN warehouse.dim_date d USING (date_key)
            WHERE s.customer_key <> -1
            GROUP BY s.customer_key
        ),
        scored AS (
            SELECT customer_key, recency_days, frequency, monetary,
                   6 - ntile(5) OVER (ORDER BY recency_days ASC) AS recency_score,
                   6 - ntile(5) OVER (ORDER BY frequency DESC) AS frequency_score
            FROM customer_agg
        ),
        segmented AS (
            SELECT *,
                   CASE
                       WHEN recency_score >= 4 AND frequency_score >= 4 THEN 'Champions'
                       WHEN recency_score >= 3 AND frequency_score >= 3 THEN 'Loyal'
                       WHEN recency_score >= 4 AND frequency_score <= 2 THEN 'New / promising'
                       WHEN recency_score <= 2 AND frequency_score >= 3 THEN 'At risk'
                       WHEN recency_score >= 3 THEN 'Needs attention'
                       ELSE 'Hibernating'
                   END AS segment
            FROM scored
        )
        SELECT segment,
               count(*) AS customers,
               round(sum(monetary), 2) AS revenue,
               round(avg(frequency), 1) AS avg_orders
        FROM segmented
        GROUP BY segment
        ORDER BY revenue DESC
        """,
    )
    customer_revenue = sum(float(row["revenue"]) for row in rfm)
    for row in rfm:
        share = float(row["revenue"]) / customer_revenue * 100 if customer_revenue else 0.0
        row["share_pct"] = round(share, 1)

    cohort_rows = _many(
        connection,
        """
        WITH first_orders AS (
            SELECT s.customer_key, min(s.date_key) AS first_date_key
            FROM warehouse.fact_sales s
            WHERE s.customer_key <> -1
            GROUP BY s.customer_key
        ),
        cohorts AS (
            SELECT f.customer_key,
                   to_char(d.full_date, 'YYYY-MM') AS cohort_month,
                   d.month_start AS cohort_start
            FROM first_orders f
            JOIN warehouse.dim_date d ON d.date_key = f.first_date_key
        ),
        sizes AS (
            SELECT cohort_month, count(*) AS cohort_size FROM cohorts GROUP BY cohort_month
        ),
        activity AS (
            SELECT DISTINCT s.customer_key, d.month_start AS activity_month
            FROM warehouse.fact_sales s
            JOIN warehouse.dim_date d USING (date_key)
            WHERE s.customer_key <> -1
        ),
        joined AS (
            SELECT c.cohort_month, s.cohort_size, c.customer_key,
                   (extract(year FROM a.activity_month) - extract(year FROM c.cohort_start)) * 12
                   + (extract(month FROM a.activity_month)
                      - extract(month FROM c.cohort_start)) AS month_index
            FROM cohorts c
            JOIN sizes s USING (cohort_month)
            JOIN activity a ON a.customer_key = c.customer_key
            WHERE a.activity_month >= c.cohort_start
        )
        SELECT cohort_month, cohort_size, month_index,
               count(DISTINCT customer_key) AS active_customers,
               round(100.0 * count(DISTINCT customer_key) / cohort_size, 1) AS retention_pct
        FROM joined
        WHERE month_index BETWEEN 0 AND 12
        GROUP BY cohort_month, cohort_size, month_index
        ORDER BY cohort_month, month_index
        """,
    )

    cohorts: dict[str, Any] = {"months": list(range(13)), "rows": []}
    by_cohort: dict[str, dict[str, Any]] = {}
    for row in cohort_rows:
        cohort = row["cohort_month"]
        entry = by_cohort.setdefault(
            cohort, {"cohort": cohort, "size": row["cohort_size"], "values": [None] * 13}
        )
        entry["values"][int(row["month_index"])] = row["retention_pct"]
    cohorts["rows"] = [by_cohort[key] for key in sorted(by_cohort)]

    return {
        "kpis": kpis,
        "monthly": monthly,
        "top_countries": top_countries,
        "top_products": top_products,
        "rfm": rfm,
        "cohorts": cohorts,
        "table_rows": table_rows(connection),
    }
