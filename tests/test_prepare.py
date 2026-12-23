import pandas as pd

from aliran.prepare import build_segments, prepare


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "InvoiceNo": ["536365", "536365", "C536366", "536367", "536368", "BAD"],
            "StockCode": ["85123A", "71053", "85123A", "71053", "85123A", "71053"],
            "Description": ["  White  heart ", None, "Return", "Zero qty", "Free sample", "Bad row"],
            "Quantity": [6, 2, -1, 0, 1, 1],
            "InvoiceDate": pd.to_datetime(
                [
                    "2010-12-01 08:26",
                    "2010-12-01 08:26",
                    "2010-12-02 09:00",
                    "2010-12-03 10:00",
                    "2010-12-04 11:00",
                    None,
                ]
            ),
            "UnitPrice": [2.55, 3.39, 2.55, 3.39, 0.0, 1.0],
            "CustomerID": [17850, 17850, 17850, None, 17851, 17851],
            "Country": ["United Kingdom"] * 6,
        }
    )


def test_prepare_classifies_rows():
    prepared, accounting = prepare(sample_frame())
    assert accounting["extracted_rows"] == 6
    assert accounting["dropped_invalid_rows"] == 1
    assert accounting["sales_rows"] == 3
    assert accounting["return_rows"] == 1
    assert accounting["excluded_adjustment_rows"] == 1
    assert len(prepared) == 5
    assert prepared["source_row_id"].tolist() == [2, 3, 4, 5, 6]
    assert prepared["is_cancelled"].tolist() == [False, False, True, False, False]
    assert prepared["is_sale"].tolist() == [True, True, False, False, True]
    assert prepared["is_return"].tolist() == [False, False, True, False, False]


def test_prepare_cleans_text_and_guest_customer():
    prepared, _ = prepare(sample_frame())
    assert prepared.iloc[0]["description"] == "White heart"
    assert pd.isna(prepared.iloc[1]["description"])
    zero_qty_row = prepared.loc[prepared["source_row_id"] == 5].iloc[0]
    assert pd.isna(zero_qty_row["customer_id"])
    assert zero_qty_row["country"] == "United Kingdom"


def test_build_segments_is_exclusive():
    assert build_segments(5, 5) == "Champions"
    assert build_segments(3, 3) == "Loyal"
    assert build_segments(5, 1) == "New / promising"
    assert build_segments(1, 4) == "At risk"
    assert build_segments(3, 1) == "Needs attention"
    assert build_segments(1, 1) == "Hibernating"


def test_negative_price_adjustment_is_excluded():
    frame = sample_frame()
    frame.loc[0, "InvoiceNo"] = "A563186"
    frame.loc[0, "UnitPrice"] = -11062.06
    prepared, accounting = prepare(frame)
    row = prepared.loc[prepared["invoice_no"] == "A563186"].iloc[0]
    assert bool(row["is_sale"]) is False
    assert bool(row["is_return"]) is False
    assert accounting["excluded_adjustment_rows"] == 2
