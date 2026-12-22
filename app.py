"""Obsidian & Velvet Streamlit dashboard for the local DuckDB weather lakehouse."""

from __future__ import annotations

import html
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"

# Obsidian Black & Velvet palette
GRID_COLOR = "#261E2E"
TEXT_PRIMARY = "#F2EDF1"
TEXT_MUTED = "#A99EA8"
VELVET_ROSE = "#D46A92"
SOFT_LAVENDER = "#8E84B8"
CHAMPAGNE = "#D9B68C"
DUSTY_AMETHYST = "#A678B4"
TEAL_MIST = "#78A8B2"

CITY_PALETTE = [
    "#D46A92",  # velvet rose
    "#D9B68C",  # warm champagne
    "#8E84B8",  # soft lavender
    "#78A8B2",  # muted teal mist
    "#C87D6C",  # terracotta blush
    "#9EB08A",  # dusty sage
    "#C78EC0",  # orchid silk
    "#8FA1D0",  # twilight periwinkle
]

st.set_page_config(
    page_title="Weather Lakehouse Dashboard",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_theme_css() -> None:
    """Apply an Obsidian Black & Velvet editorial theme across the dashboard."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Playfair+Display:wght@500;600&display=swap');

        .stApp {
            background:
                radial-gradient(ellipse 80% 45% at 15% -5%, rgba(138, 48, 88, 0.17), transparent 60%),
                radial-gradient(ellipse 65% 40% at 92% 0%, rgba(92, 54, 118, 0.13), transparent 55%),
                #0A0A0D;
            color: #F2EDF1;
            font-family: 'DM Sans', 'Segoe UI', system-ui, sans-serif;
        }

        header[data-testid="stHeader"] {
            background: rgba(10, 10, 13, 0.75);
            backdrop-filter: blur(10px);
        }

        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0F0C14 0%, #0A080D 100%);
            border-right: 1px solid rgba(201, 132, 168, 0.15);
        }

        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3 {
            font-family: 'Playfair Display', Georgia, serif;
            color: #F2EDF1;
        }

        /* Editorial hero header */
        .hero-wrap {
            padding: 0.2rem 0 1.05rem 0;
            border-bottom: 1px solid rgba(201, 132, 168, 0.14);
            margin-bottom: 1.25rem;
        }
        .hero-eyebrow {
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: #C984A8;
            font-weight: 500;
            margin-bottom: 0.35rem;
        }
        .hero-title {
            font-family: 'Playfair Display', Georgia, serif;
            font-size: clamp(1.9rem, 3.2vw, 2.55rem);
            font-weight: 500;
            line-height: 1.15;
            color: #F7F2F5;
            margin: 0 0 0.4rem 0;
            letter-spacing: -0.01em;
        }
        .hero-subtitle {
            font-size: 0.96rem;
            color: #B4A7B3;
            max-width: 50rem;
            line-height: 1.5;
            margin: 0;
        }

        /* Native st.metric cards dressed in obsidian & velvet */
        [data-testid="stMetric"] {
            background: linear-gradient(160deg, #17131F 0%, #110E16 100%);
            border: 1px solid rgba(201, 132, 168, 0.18);
            border-radius: 14px;
            padding: 1rem 1.15rem 0.9rem 1.15rem;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }
        [data-testid="stMetric"]:hover {
            border-color: rgba(212, 106, 146, 0.46);
            transform: translateY(-1px);
        }
        [data-testid="stMetricLabel"] {
            color: #B4A7B3 !important;
            font-size: 0.8rem !important;
            letter-spacing: 0.02em;
        }
        [data-testid="stMetricValue"] {
            font-family: 'Playfair Display', Georgia, serif !important;
            color: #F7F2F5 !important;
            font-size: 1.7rem !important;
        }

        /* Story banner */
        .story-line {
            background: linear-gradient(90deg, rgba(158, 59, 99, 0.15) 0%, rgba(20, 17, 26, 0.72) 100%);
            border-left: 3px solid #B54B75;
            border-radius: 0 12px 12px 0;
            padding: 0.9rem 1.2rem;
            margin: 0.4rem 0 1.25rem 0;
            color: #EFE8EE;
            font-size: 0.96rem;
            line-height: 1.55;
        }
        .story-line strong {
            color: #E7A8C3;
            font-weight: 600;
        }

        /* Health & summary cards */
        .health-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 0.9rem;
            margin: 0.5rem 0 1.1rem 0;
        }
        .health-card {
            background: linear-gradient(160deg, #17131F 0%, #110E16 100%);
            border: 1px solid rgba(201, 132, 168, 0.16);
            border-radius: 13px;
            padding: 1rem 1.15rem;
        }
        .health-label {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #A99EA8;
            margin-bottom: 0.4rem;
        }
        .health-value {
            font-family: 'Playfair Display', Georgia, serif;
            font-size: 1.35rem;
            color: #F7F2F5;
            line-height: 1.25;
            word-break: break-word;
        }
        .health-note {
            font-size: 0.79rem;
            color: #C99BB1;
            margin-top: 0.25rem;
        }

        .status-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem;
            margin: 0.25rem 0 1.25rem 0;
        }
        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.38rem 0.85rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 500;
            border: 1px solid rgba(158, 176, 138, 0.35);
            background: rgba(158, 176, 138, 0.12);
            color: #D5E2C6;
        }
        .status-pill.warn {
            border-color: rgba(212, 106, 146, 0.45);
            background: rgba(212, 106, 146, 0.14);
            color: #F2BCD2;
        }

        /* Section headers */
        .section-heading {
            font-family: 'Playfair Display', Georgia, serif;
            font-size: 1.3rem;
            font-weight: 500;
            color: #F2EDF1;
            margin: 0.6rem 0 0.15rem 0;
        }
        .section-caption {
            font-size: 0.85rem;
            color: #9E929E;
            margin: 0 0 0.8rem 0;
        }

        /* Tabs styled cleanly */
        button[data-baseweb="tab"] {
            color: #A99EA8 !important;
            font-size: 0.94rem !important;
            font-weight: 500 !important;
            padding: 0.6rem 1rem !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #F7F2F5 !important;
        }
        [data-baseweb="tab-highlight"] {
            background-color: #D46A92 !important;
            height: 2px !important;
        }
        [data-baseweb="tab-border"] {
            background-color: rgba(201, 132, 168, 0.16) !important;
        }

        /* Velvet buttons */
        .stButton > button,
        .stDownloadButton > button {
            background: linear-gradient(135deg, #6E2947 0%, #4E2240 100%);
            color: #F7F2F5;
            border: 1px solid rgba(212, 106, 146, 0.35);
            border-radius: 10px;
            padding: 0.45rem 1rem;
            font-weight: 500;
            transition: all 0.2s ease;
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover {
            background: linear-gradient(135deg, #8B3459 0%, #652C52 100%);
            border-color: rgba(231, 168, 195, 0.62);
            color: #FFFFFF;
        }

        /* Subtle tables & expanders */
        [data-testid="stDataFrame"] {
            border: 1px solid rgba(201, 132, 168, 0.14);
            border-radius: 12px;
            overflow: hidden;
        }
        [data-testid="stExpander"] {
            background: rgba(20, 17, 26, 0.65);
            border: 1px solid rgba(201, 132, 168, 0.16);
            border-radius: 12px;
        }

        .sidebar-meta {
            background: rgba(23, 19, 30, 0.85);
            border: 1px solid rgba(201, 132, 168, 0.14);
            border-radius: 12px;
            padding: 0.8rem 0.95rem;
            margin: 0.75rem 0 1rem 0;
            font-size: 0.82rem;
            color: #B4A7B3;
            line-height: 1.55;
        }
        .sidebar-meta strong {
            color: #F2EDF1;
        }

        .journal-footer {
            margin-top: 2rem;
            padding-top: 1rem;
            border-top: 1px solid rgba(201, 132, 168, 0.14);
            font-size: 0.82rem;
            color: #8F848F;
            line-height: 1.6;
        }
        .journal-footer a {
            color: #D092B0;
            text-decoration: none;
        }
        .journal-footer a:hover {
            text-decoration: underline;
        }

        footer {visibility: hidden;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_altair_chart(chart: alt.Chart) -> alt.Chart:
    """Apply consistent obsidian & velvet styling to an Altair chart."""
    return (
        chart.configure_view(strokeWidth=0, fill="transparent")
        .configure(background="transparent")
        .configure_axis(
            domain=False,
            gridColor=GRID_COLOR,
            gridOpacity=0.75,
            tickColor=GRID_COLOR,
            labelColor=TEXT_MUTED,
            titleColor=TEXT_MUTED,
            labelFont="DM Sans, Segoe UI, sans-serif",
            titleFont="DM Sans, Segoe UI, sans-serif",
            labelFontSize=11,
            titleFontSize=12,
            titlePadding=10,
            labelPadding=6,
        )
        .configure_legend(
            labelColor="#DDD2DC",
            titleColor=TEXT_MUTED,
            labelFont="DM Sans, Segoe UI, sans-serif",
            titleFont="DM Sans, Segoe UI, sans-serif",
            labelFontSize=12,
            symbolSize=120,
            orient="top",
            padding=8,
        )
    )


def render_section_header(title: str, caption: str) -> None:
    st.markdown(
        f"""
        <div class="section-heading">{html.escape(title)}</div>
        <div class="section-caption">{html.escape(caption)}</div>
        """,
        unsafe_allow_html=True,
    )


def fmt_date(ts: pd.Timestamp) -> str:
    return f"{ts.strftime('%b')} {ts.day}"


def c_to_unit(value: float, unit: str) -> float:
    return (value * 9.0 / 5.0 + 32.0) if unit == "°F" else value


def diff_to_unit(delta_c: float, unit: str) -> float:
    return (delta_c * 9.0 / 5.0) if unit == "°F" else delta_c


def apply_temp_unit(df: pd.DataFrame, unit: str) -> pd.DataFrame:
    """Add display columns in the selected temperature unit without altering raw Celsius columns."""
    out = df.copy()
    if unit == "°F":
        out["temp_max"] = (out["temp_max_c"] * 9.0 / 5.0 + 32.0).round(2)
        out["temp_min"] = (out["temp_min_c"] * 9.0 / 5.0 + 32.0).round(2)
        out["avg_max_7d"] = (out["avg_max_temp_7d"] * 9.0 / 5.0 + 32.0).round(2)
        out["temp_swing"] = (out["temp_swing_c"] * 9.0 / 5.0).round(2)
    else:
        out["temp_max"] = out["temp_max_c"]
        out["temp_min"] = out["temp_min_c"]
        out["avg_max_7d"] = out["avg_max_temp_7d"]
        out["temp_swing"] = out["temp_swing_c"]
    return out


def to_sparkline(series: pd.Series) -> list[float]:
    return [round(float(v), 2) for v in series.fillna(0.0).tolist()]


def describe_rain(total_mm: float) -> str:
    if total_mm <= 0.1:
        return "dry skies throughout"
    if total_mm < 5:
        return "just a light sprinkle"
    if total_mm < 20:
        return "passing showers on and off"
    if total_mm < 50:
        return "a fairly rainy stretch"
    return "plenty of rainfall"


def describe_temp_delta(diff: float, unit: str) -> str:
    if abs(diff) < 0.3:
        return "right around its 7-day usual"
    if diff > 0:
        return f"{diff:.1f} {unit} warmer than its 7-day usual"
    return f"{abs(diff):.1f} {unit} cooler than its 7-day usual"


@st.cache_data(ttl=60)
def load_mart_data(db_path_str: str) -> pd.DataFrame:
    """Load mart_daily_city_metrics from DuckDB in read-only mode."""
    with duckdb.connect(db_path_str, read_only=True) as con:
        df = con.execute(
            """
            SELECT
                city,
                observation_date,
                temp_max_c,
                temp_min_c,
                precip_mm,
                temp_swing_c,
                avg_max_temp_7d,
                ingested_at
            FROM mart_daily_city_metrics
            ORDER BY city, observation_date
            """
        ).df()
    df["observation_date"] = pd.to_datetime(df["observation_date"])
    df["ingested_at"] = pd.to_datetime(df["ingested_at"], utc=True)
    return df


@st.cache_data(ttl=60)
def load_pipeline_health(db_path_str: str) -> dict[str, object]:
    """Query live row counts, coverage, freshness, and DQ checks from DuckDB."""
    with duckdb.connect(db_path_str, read_only=True) as con:
        summary = con.execute(
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT city) AS city_count,
                MIN(observation_date) AS min_date,
                MAX(observation_date) AS max_date,
                MAX(ingested_at) AS latest_ingested_at
            FROM mart_daily_city_metrics
            """
        ).fetchone()
        dup_count = con.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT city, observation_date
                FROM mart_daily_city_metrics
                GROUP BY city, observation_date
                HAVING COUNT(*) > 1
            )
            """
        ).fetchone()[0]
        null_count = con.execute(
            """
            SELECT COUNT(*)
            FROM mart_daily_city_metrics
            WHERE city IS NULL
               OR observation_date IS NULL
               OR temp_max_c IS NULL
               OR temp_min_c IS NULL
               OR temp_swing_c IS NULL
               OR avg_max_temp_7d IS NULL
            """
        ).fetchone()[0]
        inverted_temp_count = con.execute(
            "SELECT COUNT(*) FROM mart_daily_city_metrics WHERE temp_max_c < temp_min_c"
        ).fetchone()[0]

    latest_ts = pd.to_datetime(summary[4], utc=True)
    return {
        "total_rows": int(summary[0]),
        "city_count": int(summary[1]),
        "min_date": pd.to_datetime(summary[2]),
        "max_date": pd.to_datetime(summary[3]),
        "latest_ingested_at": latest_ts,
        "dup_count": int(dup_count),
        "null_count": int(null_count),
        "inverted_temp_count": int(inverted_temp_count),
    }


def render_missing_db_message() -> None:
    st.markdown(
        """
        <div class="story-line">
            <strong>Your weather warehouse isn't populated yet.</strong> Run these two commands
            from PowerShell to ingest Open-Meteo data and build DuckDB tables:
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.code(
        "python src/extract_load.py\npython src/transform.py",
        language="powershell",
    )


def render_kpi_row(filtered_df: pd.DataFrame, is_all_cities: bool, unit: str) -> None:
    """Render top 4 st.metric KPI cards with native sparklines."""
    daily_df = (
        filtered_df.groupby("observation_date", as_index=False)
        .agg(
            temp_max=("temp_max", "mean"),
            temp_min=("temp_min", "mean"),
            avg_max_7d=("avg_max_7d", "mean"),
            max_swing=("temp_swing", "max"),
            precip_mm=("precip_mm", "sum"),
        )
        .sort_values("observation_date")
    )
    latest_day = daily_df.iloc[-1]
    latest_max = float(latest_day["temp_max"])
    latest_min = float(latest_day["temp_min"])
    latest_roll = float(latest_day["avg_max_7d"])
    delta_vs_roll = latest_max - latest_roll

    biggest_swing_row = filtered_df.loc[filtered_df["temp_swing"].idxmax()]
    biggest_swing = float(biggest_swing_row["temp_swing"])
    total_precip = float(filtered_df["precip_mm"].sum())

    swing_note = (
        f"{biggest_swing_row['city']} · {fmt_date(biggest_swing_row['observation_date'])}"
        if is_all_cities
        else f"On {fmt_date(biggest_swing_row['observation_date'])}"
    )

    max_label = "Latest Avg Max Temp" if is_all_cities else "Latest Max Temp"
    min_label = "Latest Avg Min Temp" if is_all_cities else "Latest Min Temp"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        label=max_label,
        value=f"{latest_max:.1f} {unit}",
        delta=f"{delta_vs_roll:+.1f} {unit} vs 7d avg",
        chart_data=to_sparkline(daily_df["temp_max"]),
        chart_type="line",
        border=True,
    )
    c2.metric(
        label=min_label,
        value=f"{latest_min:.1f} {unit}",
        delta=f"On {fmt_date(latest_day['observation_date'])}",
        delta_color="off",
        chart_data=to_sparkline(daily_df["temp_min"]),
        chart_type="line",
        border=True,
    )
    c3.metric(
        label="Biggest Daily Swing",
        value=f"{biggest_swing:.1f} {unit}",
        delta=swing_note,
        delta_color="off",
        chart_data=to_sparkline(daily_df["max_swing"]),
        chart_type="line",
        border=True,
    )
    c4.metric(
        label="Total Precipitation",
        value=f"{total_precip:.1f} mm",
        delta=f"{len(daily_df)} day{'s' if len(daily_df) != 1 else ''} selected",
        delta_color="off",
        chart_data=to_sparkline(daily_df["precip_mm"]),
        chart_type="bar",
        border=True,
    )


def render_overview_tab(
    filtered_df: pd.DataFrame,
    selected_city: str,
    is_all_cities: bool,
    unit: str,
) -> None:
    """Overview tab with narrative summary and side-by-side temperature & rain charts."""
    daily_df = (
        filtered_df.groupby("observation_date", as_index=False)
        .agg(
            temp_max=("temp_max", "mean"),
            temp_min=("temp_min", "mean"),
            avg_max_7d=("avg_max_7d", "mean"),
            precip_mm=("precip_mm", "sum"),
        )
        .sort_values("observation_date")
    )
    latest = daily_df.iloc[-1]
    total_rain = float(filtered_df["precip_mm"].sum())

    if is_all_cities:
        warmest = filtered_df.loc[filtered_df["temp_max"].idxmax()]
        coolest = filtered_df.loc[filtered_df["temp_min"].idxmin()]
        wettest = filtered_df.loc[filtered_df["precip_mm"].idxmax()]
        story_html = (
            f"Across <strong>{filtered_df['city'].nunique()} cities</strong> in this window, "
            f"<strong>{html.escape(warmest['city'])}</strong> hit the warmest afternoon "
            f"(<strong>{warmest['temp_max']:.1f} {unit}</strong> on {fmt_date(warmest['observation_date'])}), "
            f"<strong>{html.escape(coolest['city'])}</strong> dipped to the chilliest morning "
            f"(<strong>{coolest['temp_min']:.1f} {unit}</strong> on {fmt_date(coolest['observation_date'])}), "
            f"and <strong>{html.escape(wettest['city'])}</strong> saw the wettest day "
            f"(<strong>{wettest['precip_mm']:.1f} mm</strong>)."
        )
        temp_caption = "Mean daily high, overnight low, and 7-day rolling trend across all cities."
        rain_caption = "Combined daily rainfall across all cities (mm)."
    else:
        delta_vs_avg = float(latest["temp_max"] - latest["avg_max_7d"])
        story_html = (
            f"On <strong>{fmt_date(latest['observation_date'])}</strong>, "
            f"<strong>{html.escape(selected_city)}</strong> reached "
            f"<strong>{latest['temp_max']:.1f} {unit}</strong> — "
            f"{html.escape(describe_temp_delta(delta_vs_avg, unit))} "
            f"(<strong>{latest['avg_max_7d']:.1f} {unit}</strong>) — "
            f"with {html.escape(describe_rain(total_rain))}."
        )
        temp_caption = f"Daytime highs, overnight lows, and smoothed 7-day rolling average in {unit}."
        rain_caption = "Daily rainfall recorded in millimetres."

    st.markdown(f'<div class="story-line">{story_html}</div>', unsafe_allow_html=True)

    col_temp, col_rain = st.columns([1.45, 1], gap="large")

    with col_temp:
        render_section_header("Temperature & 7-Day Trend", temp_caption)
        long_df = daily_df.melt(
            id_vars=["observation_date"],
            value_vars=["temp_max", "temp_min", "avg_max_7d"],
            var_name="Series",
            value_name="Temperature",
        )
        long_df["Series"] = long_df["Series"].map(
            {
                "temp_max": "Max Temp",
                "temp_min": "Min Temp",
                "avg_max_7d": "7-Day Rolling Avg",
            }
        )

        temp_chart = (
            alt.Chart(long_df)
            .mark_line(
                point=alt.OverlayMarkDef(size=54, filled=True),
                strokeWidth=2.6,
                interpolate="monotone",
            )
            .encode(
                x=alt.X("observation_date:T", title=None, axis=alt.Axis(format="%b %d")),
                y=alt.Y("Temperature:Q", title=unit, scale=alt.Scale(zero=False)),
                color=alt.Color(
                    "Series:N",
                    title=None,
                    scale=alt.Scale(
                        domain=["Max Temp", "7-Day Rolling Avg", "Min Temp"],
                        range=[VELVET_ROSE, CHAMPAGNE, SOFT_LAVENDER],
                    ),
                ),
                strokeDash=alt.StrokeDash(
                    "Series:N",
                    legend=None,
                    scale=alt.Scale(
                        domain=["Max Temp", "7-Day Rolling Avg", "Min Temp"],
                        range=[[1, 0], [6, 4], [1, 0]],
                    ),
                ),
                tooltip=[
                    alt.Tooltip("observation_date:T", title="Date", format="%b %d, %Y"),
                    alt.Tooltip("Series:N", title="Metric"),
                    alt.Tooltip("Temperature:Q", title=f"Temp ({unit})", format=".1f"),
                ],
            )
            .properties(height=340)
        )
        st.altair_chart(style_altair_chart(temp_chart), width="stretch")

    with col_rain:
        render_section_header("Daily Precipitation", rain_caption)
        rain_chart = (
            alt.Chart(daily_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color=DUSTY_AMETHYST, size=24)
            .encode(
                x=alt.X("observation_date:T", title=None, axis=alt.Axis(format="%b %d")),
                y=alt.Y("precip_mm:Q", title="mm"),
                tooltip=[
                    alt.Tooltip("observation_date:T", title="Date", format="%b %d, %Y"),
                    alt.Tooltip("precip_mm:Q", title="Precipitation (mm)", format=".1f"),
                ],
            )
            .properties(height=340)
        )
        st.altair_chart(style_altair_chart(rain_chart), width="stretch")


def render_comparison_tab(date_filtered_all_df: pd.DataFrame, unit: str) -> None:
    """City Comparison tab ranking all cities by avg max temp, temp swing, and total rain."""
    summary_df = (
        date_filtered_all_df.groupby("city", as_index=False)
        .agg(
            avg_max=("temp_max", "mean"),
            avg_min=("temp_min", "mean"),
            avg_swing=("temp_swing", "mean"),
            max_swing=("temp_swing", "max"),
            total_rain=("precip_mm", "sum"),
            rainy_days=("precip_mm", lambda s: int((s >= 0.5).sum())),
        )
        .sort_values("avg_max", ascending=False)
    )

    render_section_header(
        "All Cities Ranked Side by Side",
        f"Comparing all {len(summary_df)} cities across the selected date range ({unit}).",
    )

    c1, c2, c3 = st.columns(3, gap="medium")

    with c1:
        chart_max = (
            alt.Chart(summary_df)
            .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color=VELVET_ROSE)
            .encode(
                y=alt.Y("city:N", sort="-x", title=None),
                x=alt.X("avg_max:Q", title=f"Avg Max Temp ({unit})"),
                tooltip=[
                    alt.Tooltip("city:N", title="City"),
                    alt.Tooltip("avg_max:Q", title=f"Avg Max ({unit})", format=".1f"),
                ],
            )
            .properties(height=280, title=alt.Title("Average Max Temp", color=TEXT_PRIMARY, font="Playfair Display, Georgia, serif", fontSize=15))
        )
        st.altair_chart(style_altair_chart(chart_max), width="stretch")

    with c2:
        chart_swing = (
            alt.Chart(summary_df)
            .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color=CHAMPAGNE)
            .encode(
                y=alt.Y("city:N", sort="-x", title=None),
                x=alt.X("avg_swing:Q", title=f"Avg Temp Swing ({unit})"),
                tooltip=[
                    alt.Tooltip("city:N", title="City"),
                    alt.Tooltip("avg_swing:Q", title=f"Avg Swing ({unit})", format=".1f"),
                    alt.Tooltip("max_swing:Q", title=f"Biggest Swing ({unit})", format=".1f"),
                ],
            )
            .properties(height=280, title=alt.Title("Average Daily Swing", color=TEXT_PRIMARY, font="Playfair Display, Georgia, serif", fontSize=15))
        )
        st.altair_chart(style_altair_chart(chart_swing), width="stretch")

    with c3:
        chart_rain = (
            alt.Chart(summary_df)
            .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color=DUSTY_AMETHYST)
            .encode(
                y=alt.Y("city:N", sort="-x", title=None),
                x=alt.X("total_rain:Q", title="Total Rain (mm)"),
                tooltip=[
                    alt.Tooltip("city:N", title="City"),
                    alt.Tooltip("total_rain:Q", title="Total Rain (mm)", format=".1f"),
                    alt.Tooltip("rainy_days:Q", title="Rainy Days"),
                ],
            )
            .properties(height=280, title=alt.Title("Total Precipitation", color=TEXT_PRIMARY, font="Playfair Display, Georgia, serif", fontSize=15))
        )
        st.altair_chart(style_altair_chart(chart_rain), width="stretch")

    render_section_header(
        "City Comparison Table",
        "Sorted warmest to coolest by average daytime high.",
    )
    ranked_table = summary_df.copy()
    ranked_table.insert(0, "Rank", range(1, len(ranked_table) + 1))
    ranked_table = ranked_table.round(1).rename(
        columns={
            "city": "City",
            "avg_max": f"Avg Max ({unit})",
            "avg_min": f"Avg Min ({unit})",
            "avg_swing": f"Avg Swing ({unit})",
            "max_swing": f"Max Swing ({unit})",
            "total_rain": "Total Rain (mm)",
            "rainy_days": "Rainy Days",
        }
    )
    st.dataframe(ranked_table, width="stretch", hide_index=True)

    with st.expander("Explore multi-city 7-day rolling trend"):
        city_domain = sorted(date_filtered_all_df["city"].unique().tolist())
        multi_chart = (
            alt.Chart(date_filtered_all_df)
            .mark_line(point=alt.OverlayMarkDef(size=36, filled=True), strokeWidth=2.2, interpolate="monotone")
            .encode(
                x=alt.X("observation_date:T", title=None, axis=alt.Axis(format="%b %d")),
                y=alt.Y("avg_max_7d:Q", title=f"7-Day Avg Max ({unit})", scale=alt.Scale(zero=False)),
                color=alt.Color(
                    "city:N",
                    title=None,
                    scale=alt.Scale(domain=city_domain, range=CITY_PALETTE[: len(city_domain)]),
                ),
                tooltip=[
                    alt.Tooltip("city:N", title="City"),
                    alt.Tooltip("observation_date:T", title="Date", format="%b %d, %Y"),
                    alt.Tooltip("avg_max_7d:Q", title=f"7-Day Avg ({unit})", format=".1f"),
                ],
            )
            .properties(height=320)
        )
        st.altair_chart(style_altair_chart(multi_chart), width="stretch")


def render_health_tab(full_df: pd.DataFrame, filtered_df: pd.DataFrame, health: dict[str, object]) -> None:
    """Data & Pipeline Health tab showing warehouse stats, DQ checks, and raw mart table."""
    latest_ts: pd.Timestamp = health["latest_ingested_at"]  # type: ignore[assignment]
    min_date: pd.Timestamp = health["min_date"]  # type: ignore[assignment]
    max_date: pd.Timestamp = health["max_date"]  # type: ignore[assignment]
    day_span = int((max_date - min_date).days) + 1
    fresh_label = f"{fmt_date(latest_ts)}, {latest_ts.year} · {latest_ts.strftime('%H:%M:%S UTC')}"

    render_section_header(
        "Warehouse & Freshness Summary",
        "Live metadata read directly from data/warehouse.duckdb (read-only).",
    )
    st.markdown(
        f"""
        <div class="health-grid">
            <div class="health-card">
                <div class="health-label">Total Rows</div>
                <div class="health-value">{health["total_rows"]:,}</div>
                <div class="health-note">Table: mart_daily_city_metrics</div>
            </div>
            <div class="health-card">
                <div class="health-label">Date Coverage</div>
                <div class="health-value">{fmt_date(min_date)} – {fmt_date(max_date)}</div>
                <div class="health-note">{day_span} continuous day{"s" if day_span != 1 else ""}</div>
            </div>
            <div class="health-card">
                <div class="health-label">Distinct Cities</div>
                <div class="health-value">{health["city_count"]}</div>
                <div class="health-note">Hive-partitioned Parquet lake</div>
            </div>
            <div class="health-card">
                <div class="health-label">Latest Ingestion (UTC)</div>
                <div class="health-value" style="font-size:1.12rem;">{html.escape(fresh_label)}</div>
                <div class="health-note">Open-Meteo Forecast API</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    dup_cls = "" if health["dup_count"] == 0 else " warn"
    null_cls = "" if health["null_count"] == 0 else " warn"
    inv_cls = "" if health["inverted_temp_count"] == 0 else " warn"
    st.markdown(
        f"""
        <div class="status-strip">
            <span class="status-pill{dup_cls}">{"✓" if health["dup_count"] == 0 else "!"} Duplicates: {health["dup_count"]}</span>
            <span class="status-pill{null_cls}">{"✓" if health["null_count"] == 0 else "!"} Critical NULLs: {health["null_count"]}</span>
            <span class="status-pill{inv_cls}">{"✓" if health["inverted_temp_count"] == 0 else "!"} Inverted Temps (max &lt; min): {health["inverted_temp_count"]}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_section_header(
        "mart_daily_city_metrics",
        "Interactive view of the analytical DuckDB mart table.",
    )
    show_filtered = st.toggle("Apply sidebar city & date filters", value=False)
    table_source = filtered_df if show_filtered else full_df

    display_df = (
        table_source[
            [
                "city",
                "observation_date",
                "temp_max_c",
                "temp_min_c",
                "precip_mm",
                "temp_swing_c",
                "avg_max_temp_7d",
                "ingested_at",
            ]
        ]
        .sort_values(["observation_date", "city"], ascending=[False, True])
        .assign(
            observation_date=lambda d: d["observation_date"].dt.date,
            ingested_at=lambda d: d["ingested_at"].dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
        )
    )
    st.dataframe(display_df, width="stretch", hide_index=True)

    csv_bytes = display_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download table as CSV",
        data=csv_bytes,
        file_name="mart_daily_city_metrics.csv",
        mime="text/csv",
    )


def main() -> None:
    inject_theme_css()

    if not DB_PATH.exists():
        st.markdown(
            """
            <div class="hero-wrap">
                <div class="hero-eyebrow">Weather Lakehouse Dashboard</div>
                <h1 class="hero-title">Ready for your first forecast</h1>
                <p class="hero-subtitle">A calm local lakehouse powered by DuckDB and Hive-partitioned Parquet.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        render_missing_db_message()
        return

    try:
        full_df = load_mart_data(str(DB_PATH))
        health = load_pipeline_health(str(DB_PATH))
    except duckdb.Error as exc:
        st.error(f"Couldn't read `mart_daily_city_metrics` from DuckDB: {exc}")
        return

    if full_df.empty:
        st.warning("`mart_daily_city_metrics` exists, though no rows are loaded yet.")
        return

    min_date = full_df["observation_date"].min().date()
    max_date = full_df["observation_date"].max().date()
    latest_ts: pd.Timestamp = health["latest_ingested_at"]  # type: ignore[assignment]
    city_names = sorted(full_df["city"].unique().tolist())

    with st.sidebar:
        st.markdown("### Explore")
        selected_city = st.selectbox("City", ["All Cities"] + city_names, index=0)

        date_selection = st.date_input(
            "Date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        if isinstance(date_selection, tuple) and len(date_selection) == 2:
            start_date, end_date = date_selection
        elif isinstance(date_selection, tuple) and len(date_selection) == 1:
            start_date = end_date = date_selection[0]
        else:
            start_date = end_date = date_selection

        unit = st.radio("Temperature unit", options=["°C", "°F"], horizontal=True, index=0)

        st.markdown(
            f"""
            <div class="sidebar-meta">
                <strong>Last updated</strong><br/>
                {fmt_date(latest_ts)}, {latest_ts.year} · {latest_ts.strftime("%H:%M UTC")}<br/><br/>
                <strong>Warehouse</strong><br/>
                {health["city_count"]} cities · {health["total_rows"]:,} rows
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Refresh data", width="stretch"):
            st.cache_data.clear()
            st.rerun()

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        with st.expander("Under the hood"):
            st.caption(
                "Zero cloud, zero Docker: Hive-partitioned Parquet files queried read-only "
                "through DuckDB with automated `pytest` data-quality checks."
            )

    # Apply unit conversion and sidebar filters
    unit_df = apply_temp_unit(full_df, unit)
    date_mask = (unit_df["observation_date"].dt.date >= start_date) & (
        unit_df["observation_date"].dt.date <= end_date
    )
    date_filtered_all_df = unit_df[date_mask].copy()

    if date_filtered_all_df.empty:
        st.info("No weather readings fall inside that date range. Widen the filter in the sidebar to see data.")
        return

    is_all_cities = selected_city == "All Cities"
    filtered_df = (
        date_filtered_all_df
        if is_all_cities
        else date_filtered_all_df[date_filtered_all_df["city"] == selected_city].copy()
    )

    heading = "Global Weather Journal" if is_all_cities else f"{selected_city}, lately"
    eyebrow = (
        f"Weather Lakehouse Dashboard · {fmt_date(pd.Timestamp(start_date))} – {fmt_date(pd.Timestamp(end_date))}"
    )
    subtitle = (
        "Calm, daily weather insights across eight cities — backed by Parquet & DuckDB."
        if is_all_cities
        else f"Daytime highs, overnight lows, and rain across your selected window in {unit}."
    )
    st.markdown(
        f"""
        <div class="hero-wrap">
            <div class="hero-eyebrow">{html.escape(eyebrow)}</div>
            <h1 class="hero-title">{html.escape(heading)}</h1>
            <p class="hero-subtitle">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_kpi_row(filtered_df, is_all_cities=is_all_cities, unit=unit)

    tab_overview, tab_comparison, tab_health = st.tabs(
        ["Overview", "City Comparison", "Data & Pipeline Health"]
    )
    with tab_overview:
        render_overview_tab(filtered_df, selected_city=selected_city, is_all_cities=is_all_cities, unit=unit)
    with tab_comparison:
        render_comparison_tab(date_filtered_all_df, unit=unit)
    with tab_health:
        render_health_tab(full_df, filtered_df, health)

    st.markdown(
        """
        <div class="journal-footer">
            Built locally with DuckDB &amp; Hive-partitioned Parquet ·
            Weather data by <a href="https://open-meteo.com/" target="_blank">Open-Meteo</a>
            (<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank">CC BY 4.0</a>).
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
