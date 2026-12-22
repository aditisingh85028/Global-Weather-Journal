"""Data quality and transformation tests for the local weather lakehouse."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"
STAGING_SQL_PATH = PROJECT_ROOT / "sql" / "01_staging.sql"
RAW_GLOB_PLACEHOLDER = "data/raw/weather/**/*.parquet"


@pytest.fixture(scope="module")
def con() -> duckdb.DuckDBPyConnection:
    assert DB_PATH.exists(), (
        f"DuckDB warehouse not found at {DB_PATH}. "
        "Run 'python src/extract_load.py' and 'python src/transform.py' first."
    )
    connection = duckdb.connect(str(DB_PATH), read_only=True)
    yield connection
    connection.close()


def test_mart_table_exists_and_has_rows(con: duckdb.DuckDBPyConnection) -> None:
    tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
    assert "mart_daily_city_metrics" in tables

    row_count = con.execute("SELECT COUNT(*) FROM mart_daily_city_metrics").fetchone()[0]
    assert row_count > 0, "mart_daily_city_metrics is empty."


def test_no_duplicate_city_date_pairs(con: duckdb.DuckDBPyConnection) -> None:
    duplicates = con.execute(
        """
        SELECT city, observation_date, COUNT(*) AS cnt
        FROM mart_daily_city_metrics
        GROUP BY city, observation_date
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    assert not duplicates, f"Found duplicate (city, observation_date) rows: {duplicates}"


def test_no_nulls_in_critical_columns(con: duckdb.DuckDBPyConnection) -> None:
    critical_columns = [
        "city",
        "observation_date",
        "temp_max_c",
        "temp_min_c",
        "temp_swing_c",
        "avg_max_temp_7d",
    ]
    conditions = " OR ".join(f"{col} IS NULL" for col in critical_columns)
    null_rows = con.execute(
        f"SELECT COUNT(*) FROM mart_daily_city_metrics WHERE {conditions}"
    ).fetchone()[0]
    assert null_rows == 0, f"Found {null_rows} rows with NULLs in critical columns."


def test_temp_max_greater_or_equal_temp_min(con: duckdb.DuckDBPyConnection) -> None:
    invalid_rows = con.execute(
        """
        SELECT COUNT(*)
        FROM mart_daily_city_metrics
        WHERE temp_max_c < temp_min_c
        """
    ).fetchone()[0]
    assert invalid_rows == 0, f"Found {invalid_rows} rows where temp_max_c < temp_min_c."


def test_staging_sql_deduplicates_latest_ingestion(tmp_path: Path) -> None:
    """Verify 01_staging.sql keeps only the latest ingested_at per (city, observation_date)."""
    part_old = tmp_path / "dt=2026-01-01"
    part_new = tmp_path / "dt=2026-01-02"
    part_old.mkdir(parents=True)
    part_new.mkdir(parents=True)

    df_old = pd.DataFrame(
        [
            {
                "city": "London",
                "observation_date": "2026-01-01",
                "temp_max_c": 10.0,
                "temp_min_c": 4.0,
                "precip_mm": 1.2,
                "ingested_at": "2026-01-01T06:00:00+00:00",
            },
            {
                "city": "Tokyo",
                "observation_date": "2026-01-01",
                "temp_max_c": 12.0,
                "temp_min_c": 5.0,
                "precip_mm": 0.0,
                "ingested_at": "2026-01-01T06:00:00+00:00",
            },
        ]
    )
    df_new = pd.DataFrame(
        [
            {
                "city": "London",
                "observation_date": "2026-01-01",
                "temp_max_c": 11.5,
                "temp_min_c": 4.5,
                "precip_mm": 0.8,
                "ingested_at": "2026-01-02T06:00:00+00:00",
            }
        ]
    )

    df_old.to_parquet(part_old / "weather.parquet", index=False)
    df_new.to_parquet(part_new / "weather.parquet", index=False)

    staging_sql = STAGING_SQL_PATH.read_text(encoding="utf-8").replace(
        RAW_GLOB_PLACEHOLDER, (tmp_path / "**" / "*.parquet").as_posix()
    )

    with duckdb.connect(":memory:") as mem_con:
        mem_con.execute(staging_sql)
        rows = mem_con.execute(
            """
            SELECT city, observation_date, temp_max_c
            FROM staging_weather
            ORDER BY city, observation_date
            """
        ).fetchall()

    assert len(rows) == 2
    assert rows[0][0] == "London"
    assert rows[0][2] == pytest.approx(11.5)
    assert rows[1][0] == "Tokyo"
    assert rows[1][2] == pytest.approx(12.0)
