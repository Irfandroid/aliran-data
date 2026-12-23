"""Fixed paths and dataset metadata for Aliran Data."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
SQL_DIR = REPO_ROOT / "sql"
DASHBOARD_DATA_DIR = REPO_ROOT / "docs" / "data"

DATASET_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DATASET_PAGE = "https://archive.ics.uci.edu/dataset/352/online+retail"
DATASET_FILE = "Online Retail.xlsx"
DATASET_NAME = "Online Retail"
DATASET_CITATION = "Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository."
DEFAULT_DATABASE_URL = "postgresql://aliran:aliran@localhost:55490/aliran"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
