-- Build daily city summary mart with temperature swing and 7-day rolling max temperature.

CREATE OR REPLACE TABLE mart_daily_city_metrics AS
SELECT
    city,
    observation_date,
    ROUND(temp_max_c, 2) AS temp_max_c,
    ROUND(temp_min_c, 2) AS temp_min_c,
    ROUND(precip_mm, 2) AS precip_mm,
    ROUND(temp_max_c - temp_min_c, 2) AS temp_swing_c,
    ROUND(
        AVG(temp_max_c) OVER (
            PARTITION BY city
            ORDER BY observation_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS avg_max_temp_7d,
    ingested_at
FROM staging_weather
ORDER BY city, observation_date;
