CREATE SCHEMA IF NOT EXISTS staging;
DROP SCHEMA IF EXISTS warehouse CASCADE;
CREATE SCHEMA warehouse;

DROP TABLE IF EXISTS staging.raw_sales;
CREATE TABLE staging.raw_sales (
    source_row_id integer NOT NULL,
    invoice_no text NOT NULL,
    stock_code text NOT NULL,
    description text,
    quantity integer NOT NULL,
    invoice_date timestamp NOT NULL,
    unit_price numeric(12, 4) NOT NULL,
    customer_id bigint,
    country text NOT NULL,
    is_cancelled boolean NOT NULL,
    is_sale boolean NOT NULL,
    is_return boolean NOT NULL
);

CREATE TABLE warehouse.dim_date (
    date_key integer PRIMARY KEY,
    full_date date NOT NULL,
    year integer NOT NULL,
    month integer NOT NULL,
    year_month text NOT NULL,
    month_start date NOT NULL
);

CREATE TABLE warehouse.dim_customer (
    customer_key bigint PRIMARY KEY,
    customer_id bigint,
    country text NOT NULL,
    first_order_date date NOT NULL,
    last_order_date date NOT NULL,
    first_order_month text NOT NULL,
    is_guest boolean NOT NULL
);

CREATE TABLE warehouse.dim_product (
    stock_code text PRIMARY KEY,
    description text,
    first_seen_date date NOT NULL,
    last_seen_date date NOT NULL
);

CREATE TABLE warehouse.fact_sales (
    invoice_no text NOT NULL,
    line_no integer NOT NULL,
    date_key integer NOT NULL,
    customer_key bigint NOT NULL,
    stock_code text NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(12, 4) NOT NULL,
    revenue numeric(14, 2) NOT NULL,
    PRIMARY KEY (invoice_no, line_no)
);

CREATE TABLE warehouse.fact_returns (
    invoice_no text NOT NULL,
    line_no integer NOT NULL,
    date_key integer NOT NULL,
    customer_key bigint NOT NULL,
    stock_code text NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(12, 4) NOT NULL,
    return_value numeric(14, 2) NOT NULL,
    PRIMARY KEY (invoice_no, line_no)
);
