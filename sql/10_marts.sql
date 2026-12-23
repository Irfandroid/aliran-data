INSERT INTO warehouse.dim_date (
    date_key, full_date, year, month, year_month, month_start
)
SELECT DISTINCT
    to_char(invoice_date, 'YYYYMMDD')::integer AS date_key,
    invoice_date::date AS full_date,
    extract(year FROM invoice_date)::integer AS year,
    extract(month FROM invoice_date)::integer AS month,
    to_char(invoice_date, 'YYYY-MM') AS year_month,
    date_trunc('month', invoice_date)::date AS month_start
FROM staging.raw_sales;

INSERT INTO warehouse.dim_customer (
    customer_key, customer_id, country, first_order_date, last_order_date, first_order_month, is_guest
)
WITH base AS (
    SELECT
        coalesce(customer_id, -1) AS customer_key,
        max(country) AS country,
        min(invoice_date)::date AS first_order_date,
        max(invoice_date)::date AS last_order_date
    FROM staging.raw_sales
    GROUP BY coalesce(customer_id, -1)
)
SELECT
    customer_key,
    NULLIF(customer_key, -1) AS customer_id,
    CASE WHEN customer_key = -1 THEN 'Guest (mixed)' ELSE country END AS country,
    first_order_date,
    last_order_date,
    to_char(first_order_date, 'YYYY-MM') AS first_order_month,
    customer_key = -1 AS is_guest
FROM base;

INSERT INTO warehouse.dim_product (
    stock_code, description, first_seen_date, last_seen_date
)
SELECT
    stock_code,
    (
        array_agg(description ORDER BY invoice_date DESC)
        FILTER (WHERE description IS NOT NULL AND description <> '')
    )[1] AS description,
    min(invoice_date)::date AS first_seen_date,
    max(invoice_date)::date AS last_seen_date
FROM staging.raw_sales
GROUP BY stock_code;

INSERT INTO warehouse.fact_sales (
    invoice_no, line_no, date_key, customer_key, stock_code, quantity, unit_price, revenue
)
SELECT
    invoice_no,
    row_number() OVER (PARTITION BY invoice_no ORDER BY source_row_id) AS line_no,
    to_char(invoice_date, 'YYYYMMDD')::integer AS date_key,
    coalesce(customer_id, -1) AS customer_key,
    stock_code,
    quantity,
    unit_price,
    round(quantity * unit_price, 2) AS revenue
FROM staging.raw_sales
WHERE is_sale;

INSERT INTO warehouse.fact_returns (
    invoice_no, line_no, date_key, customer_key, stock_code, quantity, unit_price, return_value
)
SELECT
    invoice_no,
    row_number() OVER (PARTITION BY invoice_no ORDER BY source_row_id) AS line_no,
    to_char(invoice_date, 'YYYYMMDD')::integer AS date_key,
    coalesce(customer_id, -1) AS customer_key,
    stock_code,
    quantity,
    unit_price,
    round(abs(quantity) * unit_price, 2) AS return_value
FROM staging.raw_sales
WHERE is_return;
