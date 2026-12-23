CREATE INDEX fact_sales_date_idx ON warehouse.fact_sales (date_key);
CREATE INDEX fact_sales_customer_idx ON warehouse.fact_sales (customer_key);
CREATE INDEX fact_sales_product_idx ON warehouse.fact_sales (stock_code);
CREATE INDEX fact_returns_date_idx ON warehouse.fact_returns (date_key);
CREATE INDEX fact_returns_customer_idx ON warehouse.fact_returns (customer_key);
