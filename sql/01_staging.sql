-- Stage raw Hive-partitioned Parquet weather files into DuckDB.
-- Casts data types and deduplicates by (city, observation_date), keeping the latest ingested_at.

CREATE OR REPLACE TABLE staging_weather AS
WITH raw_events AS (
    SELECT
        TRIM(CAST(city AS VARCHAR)) AS city,
        CAST(observation_date AS DATE) AS observation_date,
        CAST(temp_max_c AS DOUBLE) AS temp_max_c,
        CAST(temp_min_c AS DOUBLE) AS temp_min_c,
        CAST(precip_mm AS DOUBLE) AS precip_mm,
        CAST(ingested_at AS TIMESTAMPTZ) AS ingested_at,
        CAST(dt AS DATE) AS ingested_date
    FROM read_parquet('data/raw/weather/**/*.parquet', hive_partitioning = true)
),
deduplicated AS (
    SELECT
        city,
        observation_date,
        temp_max_c,
        temp_min_c,
        precip_mm,
        ingested_at,
        ingested_date,
        ROW_NUMBER() OVER (
            PARTITION BY city, observation_date
            ORDER BY ingested_at DESC, ingested_date DESC
        ) AS row_num
    FROM raw_events
)
SELECT
    city,
    observation_date,
    temp_max_c,
    temp_min_c,
    precip_mm,
    ingested_at,
    ingested_date
FROM deduplicated
WHERE row_num = 1
ORDER BY city, observation_date;
