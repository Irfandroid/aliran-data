"""Clean raw rows and classify sales, returns, and excluded adjustments."""

from __future__ import annotations

import pandas as pd

RAW_COLUMNS = [
    "source_row_id",
    "invoice_no",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "unit_price",
    "customer_id",
    "country",
    "is_cancelled",
    "is_sale",
    "is_return",
]


def prepare(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Return cleaned rows plus row accounting.

    source_row_id is the Excel row number (header is row 1), kept so duplicate
    invoice lines still have a stable key when they enter the warehouse.
    """
    working = frame.copy()
    working.insert(0, "source_row_id", working.index + 2)
    working = working.rename(
        columns={
            "InvoiceNo": "invoice_no",
            "StockCode": "stock_code",
            "Description": "description",
            "Quantity": "quantity",
            "InvoiceDate": "invoice_date",
            "UnitPrice": "unit_price",
            "CustomerID": "customer_id",
            "Country": "country",
        }
    )

    for column in ("invoice_no", "stock_code", "country"):
        working[column] = working[column].astype("string").str.strip()
    working["description"] = (
        working["description"].astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    )
    working["invoice_date"] = pd.to_datetime(working["invoice_date"], errors="coerce")
    working["quantity"] = pd.to_numeric(working["quantity"], errors="coerce")
    working["unit_price"] = pd.to_numeric(working["unit_price"], errors="coerce")
    working["customer_id"] = pd.to_numeric(working["customer_id"], errors="coerce")

    extracted_rows = len(working)
    required = ["invoice_no", "stock_code", "invoice_date", "quantity", "unit_price", "country"]
    valid_mask = working[required].notna().all(axis=1)
    valid_mask &= working["invoice_no"].str.len() > 0
    working = working.loc[valid_mask].copy()
    dropped_invalid = extracted_rows - len(working)

    working["invoice_no"] = working["invoice_no"].astype(str)
    working["stock_code"] = working["stock_code"].astype(str)
    working["description"] = working["description"].where(working["description"].notna(), None)
    working["quantity"] = working["quantity"].astype("int64")
    working["customer_id"] = working["customer_id"].round().astype("Int64")
    working["country"] = working["country"].astype(str)

    invoice_upper = working["invoice_no"].str.upper()
    working["is_cancelled"] = invoice_upper.str.startswith("C")
    working["is_sale"] = (~working["is_cancelled"]) & (working["quantity"] > 0) & (working["unit_price"] >= 0)
    working["is_return"] = working["is_cancelled"] | (working["quantity"] < 0)

    sales_rows = int(working["is_sale"].sum())
    return_rows = int(working["is_return"].sum())
    excluded_rows = int((~working["is_sale"] & ~working["is_return"]).sum())

    accounting = {
        "extracted_rows": int(extracted_rows),
        "valid_rows": int(len(working)),
        "dropped_invalid_rows": int(dropped_invalid),
        "sales_rows": sales_rows,
        "return_rows": return_rows,
        "excluded_adjustment_rows": excluded_rows,
    }
    return working.loc[:, RAW_COLUMNS], accounting


def build_segments(recency_score: int, frequency_score: int) -> str:
    """Map RFM scores (5 is best) to a small, explainable segment set."""
    if recency_score >= 4 and frequency_score >= 4:
        return "Champions"
    if recency_score >= 3 and frequency_score >= 3:
        return "Loyal"
    if recency_score >= 4 and frequency_score <= 2:
        return "New / promising"
    if recency_score <= 2 and frequency_score >= 3:
        return "At risk"
    if recency_score >= 3:
        return "Needs attention"
    return "Hibernating"
