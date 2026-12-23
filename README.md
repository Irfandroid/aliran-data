# Aliran Data

A reproducible retail revenue warehouse. The pipeline downloads the UCI Online Retail workbook (541,909 transaction lines), cleans and classifies every row, loads a PostgreSQL star schema through `COPY`, runs data-quality assertions, exports the metrics, and publishes a static dashboard from the same run.

**Live dashboard:** https://irfandroid.github.io/aliran-data/

## What it answers

- How much net revenue does the retailer keep after returns, by month?
- Which identified markets and products contribute the most after returns?
- Which customer segments hold the revenue, and how well do monthly cohorts retain?
- Did the data pass the same checks the dashboard depends on?

## Architecture

```
UCI Online Retail.xlsx (541,909 rows)
        |
        v
extract.py  ->  prepare.py  ->  COPY into staging.raw_sales
                                      |
                                      v
                        sql/10_marts.sql (star schema)
                        dim_date, dim_customer, dim_product,
                        fact_sales (531,283), fact_returns (10,624)
                                      |
                      +---------------+---------------+
                      v                               v
              quality.py (12 SQL checks)       metrics.py (SQL)
                      |                               |
                      v                               v
                 fail run                     dashboard/data/aliran-data.json + .js
                                                      |
                                                      v
                                         static dashboard -> GitHub Pages
```

## Stack

- **Python 3.12**, pandas, calamine, psycopg 3
- **PostgreSQL 16**, SQL star schema, `COPY` load, SQL assertions
- **Docker Compose** for local Postgres
- **GitHub Actions** workflow: lint, unit tests, full pipeline against a Postgres service, integration tests, GitHub Pages deploy (definition in `ci/pipeline.yml`; copy to `.github/workflows/pipeline.yml` to activate)
- **Static HTML/CSS/JS** dashboard, no runtime dependencies or external fonts

## Quickstart

```bash
docker compose up -d
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -e ".[dev]"
aliran run
```

The first run downloads the 23 MB workbook into `data/raw/` (gitignored); later runs reuse it. The default database URL is `postgresql://aliran:aliran@localhost:55490/aliran`; override with `DATABASE_URL`.

```bash
pytest -q                       # unit tests
pytest tests/test_pipeline.py   # integration tests, after aliran run
ruff check src tests
python -m http.server 8000 -d docs
```

## Warehouse model

| Table | Grain | Rows in the published run |
| --- | --- | ---: |
| `staging.raw_sales` | One source Excel row | 541,909 |
| `warehouse.dim_date` | One calendar date | 305 |
| `warehouse.dim_customer` | One customer id, plus one guest key | 4,373 |
| `warehouse.dim_product` | One stock code | 4,070 |
| `warehouse.fact_sales` | One non-cancelled sale line | 531,283 |
| `warehouse.fact_returns` | One cancellation/return line | 10,624 |

### Cleaning rules

- Rows missing invoice number, stock code, invoice date, quantity, unit price, or country are dropped. The published run drops 0.
- Cancelled invoices (prefix `C`) and negative quantities go to `fact_returns`; positive non-cancelled quantities go to `fact_sales`.
- Two `Adjust bad debt` rows with negative unit price are excluded from both facts, so they cannot corrupt revenue. They remain in staging for audit.
- Missing customer ids share a single guest key (`-1`). Guest revenue stays in KPIs but is excluded from country, RFM, and cohort breakdowns.
- Gross sales = sum of sale-line revenue. Returns = sum of absolute return-line value. Net revenue = gross sales minus returns, attributed to the month the line occurred.

## Data-quality checks

`aliran` fails (exit code 1) if any of the 12 checks has a violation:

1. `staging_has_rows`
2. `fact_sale_keys_unique`
3. `return_keys_unique`
4. `sales_quantity_positive`
5. `sales_price_non_negative`
6. `sales_revenue_reconciles`
7. `dates_resolve`
8. `customers_resolve`
9. `products_resolve`
10. `sales_rows_match_staging`
11. `return_rows_match_staging`
12. `date_range_plausible`

## Published run (23 Dec 2026)

- 541,909 extracted rows -> 531,283 sale lines + 10,624 return lines + 2 excluded adjustments
- Gross sales GBP 10,666,684.54; returns GBP 896,812.49; net revenue GBP 9,769,872.05
- 20,726 orders, 4,339 identified customers, GBP 471.38 average order value, 8.41% return rate
- 12/12 checks passed
- 4,339 identified customers scored into RFM segments; 13 monthly cohorts with retention up to month 12

All numbers are produced by the pipeline and stored in `docs/data/aliran-data.json`.

## Limits

- Source: [Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), UCI Machine Learning Repository (Chen, D., 2015). A UK online giftware retailer, 1 Dec 2010 to 9 Dec 2011, GBP. Method demonstration, not current market data.
- Full refresh only: no incremental loads, late-arriving dimension handling, or history. A production warehouse would use dbt/Airflow plus incremental merge keys.
- Returns are matched to stock code and return month, not to the original invoice; net revenue is operational, not accounting-grade profit.
- Dashboard is a static snapshot regenerated by CI; there is no live query endpoint or authentication.
- Month 0 retention is 100% by definition, and Dec 2010 / Dec 2011 are partial months.

## Repository layout

```
src/aliran/        extract, prepare, db, quality, metrics, export, cli
sql/               00_schema.sql, 10_marts.sql, 20_indexes.sql
tests/             unit tests + PostgreSQL integration tests
docs/              static dashboard served by GitHub Pages
ci/pipeline.yml    GitHub Actions workflow (copy to .github/workflows/pipeline.yml to activate)
```
