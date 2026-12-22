"""Extract daily weather data from Open-Meteo and write Hive-partitioned Parquet."""

from __future__ import annotations

import argparse
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "weather"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 15

# 8 global cities: name -> (latitude, longitude)
CITIES: dict[str, tuple[float, float]] = {
    "London": (51.5074, -0.1278),
    "Tokyo": (35.6762, 139.6503),
    "New York": (40.7128, -74.0060),
    "Berlin": (52.5200, 13.4050),
    "Sydney": (-33.8688, 151.2093),
    "Toronto": (43.6532, -79.3832),
    "Singapore": (1.3521, 103.8198),
    "Mumbai": (19.0760, 72.8777),
}

DAILY_VARIABLES = "temperature_2m_max,temperature_2m_min,precipitation_sum"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def fetch_city_weather(
    session: requests.Session,
    city: str,
    latitude: float,
    longitude: float,
    past_days: int,
    forecast_days: int,
    ingested_at: str,
) -> list[dict[str, object]]:
    """Fetch daily forecast/history records for a single city from Open-Meteo."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": DAILY_VARIABLES,
        "timezone": "UTC",
        "past_days": past_days,
        "forecast_days": forecast_days,
    }

    logger.info("Fetching weather data for %s (lat=%s, lon=%s)...", city, latitude, longitude)
    response = session.get(OPEN_METEO_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    payload = response.json()

    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise ValueError(f"Unexpected Open-Meteo response for {city}: missing 'daily' object")

    dates = daily.get("time", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_sum", [])

    if not (len(dates) == len(temp_max) == len(temp_min) == len(precip)):
        raise ValueError(f"Mismatched daily array lengths in Open-Meteo response for {city}")

    records: list[dict[str, object]] = []
    for obs_date, tmax, tmin, rain in zip(dates, temp_max, temp_min, precip):
        records.append(
            {
                "city": city,
                "observation_date": str(obs_date),
                "temp_max_c": float(tmax) if tmax is not None else None,
                "temp_min_c": float(tmin) if tmin is not None else None,
                "precip_mm": float(rain) if rain is not None else None,
                "ingested_at": ingested_at,
            }
        )

    logger.info("Received %d daily records for %s.", len(records), city)
    return records


def write_hive_parquet(df: pd.DataFrame, output_dir: Path, ingested_date: str) -> Path:
    """Atomically write DataFrame to dt=YYYY-MM-DD/weather.parquet."""
    partition_dir = output_dir / f"dt={ingested_date}"
    partition_dir.mkdir(parents=True, exist_ok=True)
    target_path = partition_dir / "weather.parquet"

    tmp_fd, tmp_name = tempfile.mkstemp(prefix="weather_", suffix=".parquet.tmp", dir=partition_dir)
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    try:
        df.to_parquet(tmp_path, engine="pyarrow", compression="snappy", index=False)
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    return target_path


def extract_and_write(past_days: int, forecast_days: int, output_dir: Path) -> Path:
    """Extract weather data for all configured cities and save as Hive-partitioned Parquet."""
    now_utc = datetime.now(timezone.utc)
    ingested_date = now_utc.strftime("%Y-%m-%d")
    ingested_at = now_utc.isoformat()

    logger.info(
        "Starting extraction for %d cities (past_days=%d, forecast_days=%d, partition dt=%s)",
        len(CITIES),
        past_days,
        forecast_days,
        ingested_date,
    )

    all_records: list[dict[str, object]] = []
    with requests.Session() as session:
        for city, (lat, lon) in CITIES.items():
            city_records = fetch_city_weather(
                session=session,
                city=city,
                latitude=lat,
                longitude=lon,
                past_days=past_days,
                forecast_days=forecast_days,
                ingested_at=ingested_at,
            )
            all_records.extend(city_records)

    if not all_records:
        raise RuntimeError("No weather records were extracted from Open-Meteo.")

    df = pd.DataFrame(
        all_records,
        columns=[
            "city",
            "observation_date",
            "temp_max_c",
            "temp_min_c",
            "precip_mm",
            "ingested_at",
        ],
    )
    df["city"] = df["city"].astype("string")
    df["observation_date"] = df["observation_date"].astype("string")
    df["temp_max_c"] = pd.to_numeric(df["temp_max_c"], errors="coerce").astype("float64")
    df["temp_min_c"] = pd.to_numeric(df["temp_min_c"], errors="coerce").astype("float64")
    df["precip_mm"] = pd.to_numeric(df["precip_mm"], errors="coerce").astype("float64")
    df["ingested_at"] = df["ingested_at"].astype("string")

    output_path = write_hive_parquet(df, output_dir=output_dir, ingested_date=ingested_date)

    logger.info(
        "Wrote %d rows (%d cities, dates %s to %s) to %s",
        len(df),
        df["city"].nunique(),
        df["observation_date"].min(),
        df["observation_date"].max(),
        output_path,
    )
    return output_path


def _validate_int_range(value: str, name: str, minimum: int, maximum: int) -> int:
    parsed = int(value)
    if not (minimum <= parsed <= maximum):
        raise argparse.ArgumentTypeError(f"{name} must be between {minimum} and {maximum}.")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch daily weather data from Open-Meteo into Hive-partitioned Parquet."
    )
    parser.add_argument(
        "--past-days",
        type=lambda v: _validate_int_range(v, "--past-days", 0, 92),
        default=7,
        help="Number of historical days to include (0-92, default: 7).",
    )
    parser.add_argument(
        "--forecast-days",
        type=lambda v: _validate_int_range(v, "--forecast-days", 0, 16),
        default=1,
        help="Number of forecast days to include (0-16, default: 1).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Base directory for Hive-partitioned Parquet output (default: {DEFAULT_OUTPUT_DIR}).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    extract_and_write(
        past_days=args.past_days,
        forecast_days=args.forecast_days,
        output_dir=args.output_dir.resolve(),
    )


if __name__ == "__main__":
    main()
