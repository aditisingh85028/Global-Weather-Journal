# Lightweight Local Weather Lakehouse

An end-to-end, recruiter-ready Data Engineering portfolio project that runs **natively on Windows** with **zero Docker, zero WSL, zero cloud billing, and zero API keys**. It implements a pure ELT pipeline using Python, Hive-partitioned Parquet files, DuckDB, SQL window functions, automated `pytest` data-quality checks, an optional Streamlit dashboard, and GitHub Actions CI/CD.

## Architecture

```mermaid
flowchart LR
    API["Open-Meteo Forecast API<br/>(Free, No Key, UTC)"] --> EL["src/extract_load.py<br/>(requests + pyarrow)"]
    EL --> DL["Raw Data Lake<br/>data/raw/weather/dt=YYYY-MM-DD/weather.parquet"]
    DL -->|"read_parquet(..., hive_partitioning=true)"| STG["sql/01_staging.sql<br/>DuckDB: staging_weather<br/>(Type casting + ROW_NUMBER dedup)"]
    STG --> MART["sql/02_mart_daily.sql<br/>DuckDB: mart_daily_city_metrics<br/>(temp_swing_c + 7d rolling avg)"]
    MART --> DB[("data/warehouse.duckdb")]
    DB --> TEST["tests/test_pipeline.py<br/>(pytest quality checks)"]
    DB -->|"read_only=True"| APP["app.py<br/>(Streamlit Dashboard)"]
```

## Why This Stack?

Traditional data-engineering demo stacks spin up Docker containers, MinIO, Airflow, Postgres, and cloud warehouses just to move a few hundred rows. This project keeps the exact same architectural patterns — raw lake, partitioned Parquet, staged deduplication, analytical mart, DQ tests, and CI scheduling — at **$0 cost** with a lightweight local footprint:

- **No Docker / No WSL / No background daemons** — runs directly in Python 3.12 on Windows PowerShell.
- **No cloud accounts or API keys** — powered by the free Open-Meteo Forecast API.
- **Single-file OLAP warehouse** — `data/warehouse.duckdb` delivers vectorized SQL analytics right inside Python.

## Key Data Engineering Choices

- **Pure ELT separation:** `src/extract_load.py` only fetches and lands immutable-style daily snapshots in Parquet; DuckDB reads those Parquet files directly during transformation (`01_staging.sql`).
- **Columnar Parquet + Snappy compression:** Smaller footprint and faster columnar scans than CSV, with explicit schemas written via PyArrow.
- **Hive-style partitioning (`dt=YYYY-MM-DD/`):** Organizes raw lake snapshots by ingestion date so DuckDB can parse partition columns automatically with `hive_partitioning = true`.
- **Two-layer idempotency:**
  1. **File level:** Re-running `extract_load.py` on the same UTC date atomically overwrites `dt=YYYY-MM-DD/weather.parquet` via temp file + `os.replace()`.
  2. **Warehouse level:** Across multiple daily runs with overlapping `past_days=7` windows, `sql/01_staging.sql` deduplicates by `(city, observation_date)` keeping the latest `ingested_at` via `ROW_NUMBER() OVER (...)`.
- **Analytical window functions:** `sql/02_mart_daily.sql` computes `temp_swing_c` and `avg_max_temp_7d` (`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`).
- **Automated data quality:** `tests/test_pipeline.py` verifies mart existence, non-empty rows, unique `(city, observation_date)` keys, zero NULLs in critical columns, physical sanity (`temp_max_c >= temp_min_c`), and isolated staging deduplication.
- **Cross-platform paths:** Every script uses `pathlib.Path` (and POSIX globs for DuckDB) so the same code runs cleanly on Windows and Linux GitHub Actions runners.

## Repository Structure

```text
lakehouse/
├── data/
│   ├── raw/weather/          # Hive-partitioned Parquet: dt=YYYY-MM-DD/weather.parquet (gitignored)
│   └── warehouse.duckdb      # Local DuckDB warehouse file (gitignored)
├── src/
│   ├── extract_load.py       # Fetches Open-Meteo data -> writes Hive-partitioned Parquet
│   └── transform.py          # Executes SQL scripts against data/warehouse.duckdb
├── sql/
│   ├── 01_staging.sql        # Reads Parquet lake, casts types, deduplicates
│   └── 02_mart_daily.sql     # Builds daily city summary mart with rolling window function
├── tests/
│   └── test_pipeline.py      # Data-quality + deduplication pytest suite
├── app.py                    # Optional Streamlit dashboard (read-only DuckDB)
├── .github/
│   └── workflows/
│       └── pipeline.yml      # Daily cron (06:00 UTC) + manual dispatch + artifact upload
├── requirements.txt
├── .gitignore
└── README.md
```

## Quickstart (Windows PowerShell)

### 1. Create virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Run the pipeline

```powershell
# Default: 8 global cities, past_days=7, forecast_days=1
python src/extract_load.py

# Optional: customize history/forecast window
python src/extract_load.py --past-days 14 --forecast-days 1

# Build staging_weather and mart_daily_city_metrics in DuckDB
python src/transform.py
```

### 3. Run data quality tests

```powershell
pytest -v
```

### 4. Inspect DuckDB directly (optional)

```powershell
python -c "import duckdb; con = duckdb.connect('data/warehouse.duckdb', read_only=True); print(con.execute('SELECT * FROM mart_daily_city_metrics ORDER BY observation_date DESC, city LIMIT 10').df())"
```

### 5. Launch the Streamlit dashboard (optional)

```powershell
streamlit run app.py
```

> **Windows OneDrive note:** If this folder lives inside OneDrive, background sync can occasionally lock `warehouse.duckdb` or spend time syncing `.venv/`. Pausing sync briefly while running heavy jobs (or keeping the project outside OneDrive) avoids lock contention.

## Tracked Cities

London, Tokyo, New York, Berlin, Sydney, Toronto, Singapore, and Mumbai (configured in `CITIES` inside `src/extract_load.py`).

## CI/CD Automation

`.github/workflows/pipeline.yml` runs on a daily schedule (`0 6 * * *` UTC) and supports manual `workflow_dispatch`. Each run:

1. Installs `requirements.txt` on Python 3.12.
2. Executes `python src/extract_load.py` and `python src/transform.py`.
3. Runs `pytest -v` for data-quality validation.
4. Uploads `data/warehouse.duckdb` and `data/raw/` as a 14-day workflow artifact (binary warehouse files stay out of Git history).

## Data Source & Attribution

Weather data is provided by the [Open-Meteo Forecast API](https://open-meteo.com/), free for non-commercial use with no API key required, licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
