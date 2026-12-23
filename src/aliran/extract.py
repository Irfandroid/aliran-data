"""Download the raw dataset from UCI and read it into a DataFrame."""

from __future__ import annotations

import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

from .config import DATASET_FILE, DATASET_URL


def download_dataset(raw_dir: Path, force: bool = False) -> Path:
    """Return the path to the raw workbook, downloading the UCI archive if needed."""
    target = raw_dir / DATASET_FILE
    if target.exists() and not force:
        return target

    raw_dir.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(DATASET_URL, headers={"User-Agent": "aliran-data/0.1"})
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = response.read()

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        candidates = [name for name in archive.namelist() if name.lower().endswith(".xlsx")]
        if not candidates:
            raise FileNotFoundError("No .xlsx workbook inside the downloaded archive")
        with archive.open(candidates[0]) as source, target.open("wb") as sink:
            sink.write(source.read())
    return target


def read_raw(path: Path) -> pd.DataFrame:
    """Read the workbook with calamine; openpyxl takes minutes on this file."""
    frame = pd.read_excel(
        path,
        engine="calamine",
        dtype={"InvoiceNo": "string", "StockCode": "string"},
    )
    expected = {
        "InvoiceNo",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "UnitPrice",
        "CustomerID",
        "Country",
    }
    missing = expected.difference(frame.columns)
    if missing:
        raise ValueError(f"Raw dataset is missing columns: {sorted(missing)}")
    return frame
