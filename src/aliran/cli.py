"""Command line entry point: extract, load, model, check, and export."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import __version__
from .config import (
    DASHBOARD_DATA_DIR,
    DATA_RAW_DIR,
    DATASET_CITATION,
    DATASET_NAME,
    DATASET_PAGE,
    DATASET_URL,
    database_url,
)
from .db import connect, copy_raw_sales, run_sql_file
from .export import write_payload
from .extract import download_dataset, read_raw
from .metrics import collect
from .prepare import prepare
from .quality import run_checks

WIB = timezone(timedelta(hours=7))


def _log(message: str) -> None:
    print(f"[aliran] {message}", flush=True)


def run(skip_download: bool = False, output_dir: Path | None = None) -> int:
    started = time.perf_counter()
    _log(f"version {__version__}")
    raw_path = DATA_RAW_DIR / "Online Retail.xlsx"
    if skip_download:
        if not raw_path.exists():
            raise FileNotFoundError(f"--skip-download set but {raw_path} does not exist")
    else:
        raw_path = download_dataset(DATA_RAW_DIR)
    _log(f"raw workbook: {raw_path}")

    raw = read_raw(raw_path)
    _log(f"extracted {len(raw)} raw rows")
    prepared, accounting = prepare(raw)
    _log(
        f"classified rows: sales={accounting['sales_rows']} returns={accounting['return_rows']} "
        f"excluded={accounting['excluded_adjustment_rows']} "
        f"dropped_invalid={accounting['dropped_invalid_rows']}"
    )

    with connect(database_url()) as connection:
        run_sql_file(connection, "00_schema.sql")
        copied = copy_raw_sales(connection, prepared)
        _log(f"copied {copied} rows into staging.raw_sales")
        run_sql_file(connection, "10_marts.sql")
        _log("built dimensions and facts")
        run_sql_file(connection, "20_indexes.sql")
        _log("indexes ready")

        checks = run_checks(connection)
        metrics = collect(connection)

    failed = [check for check in checks if not check["passed"]]
    payload = {
        "generated_at": datetime.now(WIB).isoformat(timespec="seconds"),
        "source": {
            "name": DATASET_NAME,
            "page": DATASET_PAGE,
            "url": DATASET_URL,
            "citation": DATASET_CITATION,
            "rows_extracted": accounting["extracted_rows"],
            "date_min": metrics["kpis"]["first_sale_date"],
            "date_max": metrics["kpis"]["last_sale_date"],
        },
        "pipeline": {
            "version": __version__,
            "duration_seconds": round(time.perf_counter() - started, 1),
            "checks_passed": len(checks) - len(failed),
            "checks_total": len(checks),
            "accounting": accounting,
            "checks": checks,
        },
        **metrics,
    }
    target = output_dir or DASHBOARD_DATA_DIR
    json_path, js_path = write_payload(payload, target)
    _log(
        f"checks {len(checks) - len(failed)}/{len(checks)} passed; payload -> {json_path} and {js_path}"
    )
    if failed:
        for check in failed:
            _log(f"FAILED {check['name']}: {check['violations']} violations")
        return 1
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="aliran", description="Retail revenue warehouse pipeline")
    parser.add_argument("command", nargs="?", default="run", choices=["run", "checks"])
    parser.add_argument("--skip-download", action="store_true", help="use data/raw/Online Retail.xlsx")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.command == "checks":
        with connect(database_url()) as connection:
            checks = run_checks(connection)
        failed = [check for check in checks if not check["passed"]]
        for check in checks:
            state = "PASS" if check["passed"] else "FAIL"
            print(f"{state} {check['name']} ({check['violations']} violations)")
        sys.exit(1 if failed else 0)

    sys.exit(run(skip_download=args.skip_download, output_dir=args.output_dir))


if __name__ == "__main__":
    main()
