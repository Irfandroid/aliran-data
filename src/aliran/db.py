"""PostgreSQL loading and SQL model execution."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import psycopg

from .config import SQL_DIR
from .prepare import RAW_COLUMNS


def connect(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url)


def run_sql_file(connection: psycopg.Connection, name: str) -> None:
    sql = (Path(SQL_DIR) / name).read_text(encoding="utf-8")
    with connection.cursor() as cursor:
        cursor.execute(sql)


def copy_raw_sales(connection: psycopg.Connection, frame: pd.DataFrame) -> int:
    columns = ", ".join(RAW_COLUMNS)
    statement = f"COPY staging.raw_sales ({columns}) FROM STDIN"
    rows = frame.loc[:, RAW_COLUMNS].astype(object).where(pd.notna(frame.loc[:, RAW_COLUMNS]), None)
    count = 0
    with connection.cursor() as cursor:
        with cursor.copy(statement) as copy:
            for row in rows.itertuples(index=False, name=None):
                copy.write_row(row)
                count += 1
    return count
