"""Execute SQL transformation scripts against the local DuckDB warehouse."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw" / "weather"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"
SQL_DIR = PROJECT_ROOT / "sql"
RAW_GLOB_PLACEHOLDER = "data/raw/weather/**/*.parquet"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_transformations(raw_dir: Path, db_path: Path, sql_dir: Path = SQL_DIR) -> None:
    """Run staging and mart SQL scripts against DuckDB."""
    parquet_files = sorted(raw_dir.rglob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(
            f"No Parquet files found under {raw_dir}. Run 'python src/extract_load.py' first."
        )

    db_path.parent.mkdir(parents=True, exist_ok=True)
    raw_glob = (raw_dir / "**" / "*.parquet").as_posix()

    sql_files = [
        sql_dir / "01_staging.sql",
        sql_dir / "02_mart_daily.sql",
    ]
    for sql_file in sql_files:
        if not sql_file.exists():
            raise FileNotFoundError(f"SQL script not found: {sql_file}")

    logger.info("Found %d Parquet file(s) under %s", len(parquet_files), raw_dir)
    logger.info("Connecting to DuckDB warehouse at %s", db_path)

    with duckdb.connect(str(db_path)) as con:
        for sql_file in sql_files:
            sql_text = sql_file.read_text(encoding="utf-8")
            # Resolve relative Parquet glob to POSIX path so execution works from any cwd.
            sql_text = sql_text.replace(RAW_GLOB_PLACEHOLDER, raw_glob)
            logger.info("Executing %s...", sql_file.name)
            con.execute(sql_text)

        staging_count = con.execute("SELECT COUNT(*) FROM staging_weather").fetchone()[0]
        mart_stats = con.execute(
            """
            SELECT
                COUNT(*) AS row_count,
                COUNT(DISTINCT city) AS city_count,
                MIN(observation_date) AS min_date,
                MAX(observation_date) AS max_date
            FROM mart_daily_city_metrics
            """
        ).fetchone()

    row_count, city_count, min_date, max_date = mart_stats
    logger.info("staging_weather rows: %d", staging_count)
    logger.info(
        "mart_daily_city_metrics rows: %d (%d cities, dates %s to %s)",
        row_count,
        city_count,
        min_date,
        max_date,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run DuckDB SQL transformations over Hive-partitioned weather Parquet files."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help=f"Directory containing Hive-partitioned weather Parquet files (default: {DEFAULT_RAW_DIR}).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Path to DuckDB warehouse file (default: {DEFAULT_DB_PATH}).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_transformations(raw_dir=args.raw_dir.resolve(), db_path=args.db_path.resolve())


if __name__ == "__main__":
    main()
