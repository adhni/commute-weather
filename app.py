from __future__ import annotations

import sys
from datetime import date, timedelta
from typing import Any

import pandas as pd
import requests
import streamlit as st
from streamlit import runtime


FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARIABLES = ["temperature_2m", "uv_index"]
COMMUTE_HOURS = {"9am": 9, "5pm": 17}
DEFAULT_SELECTED_CITY_NAMES = [
    "Melbourne",
    "Singapore",
    "Bangkok",
    "Ho Chi Minh City",
    "Tokyo",
    "Mumbai",
    "Dubai",
    "London",
    "New York",
    "Los Angeles",
]

# Keep city metadata in one place so adding more locations later is simple.
DEFAULT_CITIES = [
    {"city": "Melbourne", "country": "Australia", "latitude": -37.8136, "longitude": 144.9631},
    {"city": "Sydney", "country": "Australia", "latitude": -33.8688, "longitude": 151.2093},
    {"city": "Jakarta", "country": "Indonesia", "latitude": -6.2088, "longitude": 106.8456},
    {"city": "Surabaya", "country": "Indonesia", "latitude": -7.2575, "longitude": 112.7521},
    {"city": "Singapore", "country": "Singapore", "latitude": 1.3521, "longitude": 103.8198},
    {"city": "Bangkok", "country": "Thailand", "latitude": 13.7563, "longitude": 100.5018},
    {"city": "Ho Chi Minh City", "country": "Vietnam", "latitude": 10.8231, "longitude": 106.6297},
    {"city": "Manila", "country": "Philippines", "latitude": 14.5995, "longitude": 120.9842},
    {"city": "Kuala Lumpur", "country": "Malaysia", "latitude": 3.1390, "longitude": 101.6869},
    {"city": "Hong Kong", "country": "Hong Kong", "latitude": 22.3193, "longitude": 114.1694},
    {"city": "Taipei", "country": "Taiwan", "latitude": 25.0330, "longitude": 121.5654},
    {"city": "Tokyo", "country": "Japan", "latitude": 35.6762, "longitude": 139.6503},
    {"city": "Seoul", "country": "South Korea", "latitude": 37.5665, "longitude": 126.9780},
    {"city": "Mumbai", "country": "India", "latitude": 19.0760, "longitude": 72.8777},
    {"city": "Delhi", "country": "India", "latitude": 28.6139, "longitude": 77.2090},
    {"city": "Bengaluru", "country": "India", "latitude": 12.9716, "longitude": 77.5946},
    {"city": "Dubai", "country": "United Arab Emirates", "latitude": 25.2048, "longitude": 55.2708},
    {"city": "London", "country": "United Kingdom", "latitude": 51.5072, "longitude": -0.1276},
    {"city": "Paris", "country": "France", "latitude": 48.8566, "longitude": 2.3522},
    {"city": "New York", "country": "United States", "latitude": 40.7128, "longitude": -74.0060},
    {"city": "Los Angeles", "country": "United States", "latitude": 34.0522, "longitude": -118.2437},
]


def city_label(city_meta: dict[str, Any]) -> str:
    return f"{city_meta['city']}, {city_meta['country']}"


def city_is_default(city_meta: dict[str, Any]) -> bool:
    return city_meta["city"] in DEFAULT_SELECTED_CITY_NAMES


@st.cache_data(show_spinner=False)
def fetch_city_weather(city_meta: dict[str, Any], selected_date: date) -> tuple[pd.DataFrame, str]:
    """Fetch hourly weather in the city's local timezone for a single date."""
    params = {
        "latitude": city_meta["latitude"],
        "longitude": city_meta["longitude"],
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": "auto",
        "start_date": selected_date.isoformat(),
        "end_date": selected_date.isoformat(),
    }

    response = requests.get(FORECAST_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    hourly = payload.get("hourly", {})
    hourly_times = hourly.get("time", [])
    hourly_frame = pd.DataFrame(
        {
            "time": pd.to_datetime(hourly_times),
            "temperature_2m": hourly.get("temperature_2m", []),
            "uv_index": hourly.get("uv_index", []),
        }
    )
    timezone_name = payload.get("timezone", "Local")
    return hourly_frame, timezone_name


def extract_commute_row(
    city_meta: dict[str, Any],
    hourly_frame: pd.DataFrame,
    timezone_name: str,
    selected_date: date,
) -> dict[str, Any]:
    """Extract 9am and 5pm commute values from hourly data."""
    row: dict[str, Any] = {
        "city": city_meta["city"],
        "country": city_meta["country"],
        "timezone": timezone_name,
        "9am temperature": pd.NA,
        "9am UV index": pd.NA,
        "5pm temperature": pd.NA,
        "5pm UV index": pd.NA,
        "temperature difference": pd.NA,
        "status": "ok",
    }

    if hourly_frame.empty:
        row["status"] = "No hourly data returned"
        return row

    target_day = pd.Timestamp(selected_date)
    local_day = hourly_frame.loc[hourly_frame["time"].dt.normalize() == target_day].copy()

    if local_day.empty:
        row["status"] = "Selected date not available"
        return row

    for label, hour in COMMUTE_HOURS.items():
        hour_match = local_day.loc[local_day["time"].dt.hour == hour]
        if hour_match.empty:
            continue

        first_match = hour_match.iloc[0]
        row[f"{label} temperature"] = first_match.get("temperature_2m", pd.NA)
        row[f"{label} UV index"] = first_match.get("uv_index", pd.NA)

    temp_9am = row["9am temperature"]
    temp_5pm = row["5pm temperature"]
    if pd.notna(temp_9am) and pd.notna(temp_5pm):
        row["temperature difference"] = temp_5pm - temp_9am

    missing_fields = [
        column
        for column in ["9am temperature", "9am UV index", "5pm temperature", "5pm UV index"]
        if pd.isna(row[column])
    ]
    if missing_fields:
        row["status"] = "Missing one or more commute-hour values"

    return row


def build_comparison_dataframe(selected_cities: list[dict[str, Any]], selected_date: date) -> tuple[pd.DataFrame, list[str]]:
    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for city_meta in selected_cities:
        try:
            hourly_frame, timezone_name = fetch_city_weather(city_meta, selected_date)
            rows.append(extract_commute_row(city_meta, hourly_frame, timezone_name, selected_date))
        except requests.RequestException as exc:
            errors.append(f"{city_label(city_meta)}: {exc}")
            rows.append(
                {
                    "city": city_meta["city"],
                    "country": city_meta["country"],
                    "timezone": pd.NA,
                    "9am temperature": pd.NA,
                    "9am UV index": pd.NA,
                    "5pm temperature": pd.NA,
                    "5pm UV index": pd.NA,
                    "temperature difference": pd.NA,
                    "status": "Request failed",
                }
            )

    comparison_df = pd.DataFrame(rows)
    if comparison_df.empty:
        comparison_df = pd.DataFrame(
            columns=[
                "city",
                "country",
                "timezone",
                "9am temperature",
                "9am UV index",
                "5pm temperature",
                "5pm UV index",
                "temperature difference",
                "status",
            ]
        )

    return comparison_df, errors


def make_chart_frame(df: pd.DataFrame, first_column: str, second_column: str) -> pd.DataFrame:
    chart_df = df[["city", first_column, second_column]].copy()
    chart_df = chart_df.set_index("city")
    return chart_df.apply(pd.to_numeric, errors="coerce")


def prepare_display_dataframe(comparison_df: pd.DataFrame) -> pd.DataFrame:
    display_df = comparison_df[
        [
            "city",
            "country",
            "9am temperature",
            "9am UV index",
            "5pm temperature",
            "5pm UV index",
            "temperature difference",
        ]
    ].copy()

    numeric_columns = [
        "9am temperature",
        "9am UV index",
        "5pm temperature",
        "5pm UV index",
        "temperature difference",
    ]
    for column in numeric_columns:
        display_df[column] = pd.to_numeric(display_df[column], errors="coerce").round(1)

    return display_df.rename(
        columns={
            "9am temperature": "9:00 AM temp (C)",
            "9am UV index": "9:00 AM UV",
            "5pm temperature": "5:00 PM temp (C)",
            "5pm UV index": "5:00 PM UV",
            "temperature difference": "Temp change (C)",
        }
    )


def build_summary_metrics(comparison_df: pd.DataFrame) -> dict[str, Any]:
    metrics_df = comparison_df.copy()
    numeric_columns = [
        "9am temperature",
        "5pm temperature",
        "temperature difference",
    ]
    for column in numeric_columns:
        metrics_df[column] = pd.to_numeric(metrics_df[column], errors="coerce")

    complete_rows = metrics_df["status"].eq("ok").sum()
    avg_9am = metrics_df["9am temperature"].mean()
    avg_5pm = metrics_df["5pm temperature"].mean()
    biggest_swing_row = metrics_df.loc[metrics_df["temperature difference"].abs().idxmax()] if metrics_df["temperature difference"].notna().any() else None

    return {
        "complete_rows": int(complete_rows),
        "avg_9am": avg_9am,
        "avg_5pm": avg_5pm,
        "biggest_swing": biggest_swing_row,
    }


def format_metric_value(value: float | pd.Series | None, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{value:.1f}{suffix}"


def main() -> None:
    st.set_page_config(page_title="Commute Weather Compare", layout="wide")
    st.title("Commute Weather Compare")
    st.write(
        "Compare local commuting weather across cities using Open-Meteo hourly forecasts. "
        "Every city is evaluated in its own local timezone at 9:00 AM and 5:00 PM."
    )

    today = date.today()
    max_forecast_date = today + timedelta(days=15)
    city_options = {city_label(city_meta): city_meta for city_meta in DEFAULT_CITIES}
    default_labels = [city_label(city_meta) for city_meta in DEFAULT_CITIES if city_is_default(city_meta)]

    with st.sidebar:
        st.header("Controls")
        st.caption(f"{len(DEFAULT_CITIES)} cities available across Asia, Australia, Europe, the Middle East, and the US.")
        selected_date = st.date_input(
            "Forecast date",
            value=today,
            min_value=today,
            max_value=max_forecast_date,
            help="Open-Meteo forecast data is available for upcoming dates only.",
        )
        selected_labels = st.multiselect(
            "Cities",
            options=list(city_options.keys()),
            default=default_labels,
        )
        st.caption("The default set is curated for a quick global comparison. Add more cities as needed.")

    if not selected_labels:
        st.info("Select at least one city to compare.")
        return

    selected_cities = [city_options[label] for label in selected_labels]
    comparison_df, errors = build_comparison_dataframe(selected_cities, selected_date)
    display_df = prepare_display_dataframe(comparison_df)
    summary_metrics = build_summary_metrics(comparison_df)

    if errors:
        st.warning("Some city requests failed. The comparison still renders, with blanks for missing values.")

    metric_col_1, metric_col_2, metric_col_3, metric_col_4 = st.columns(4)
    metric_col_1.metric("Cities selected", len(selected_labels))
    metric_col_2.metric("Complete city rows", summary_metrics["complete_rows"])
    metric_col_3.metric("Avg 9:00 AM temp", format_metric_value(summary_metrics["avg_9am"], " C"))
    metric_col_4.metric("Avg 5:00 PM temp", format_metric_value(summary_metrics["avg_5pm"], " C"))

    biggest_swing_row = summary_metrics["biggest_swing"]
    if biggest_swing_row is not None:
        st.caption(
            f"Largest temperature swing: {biggest_swing_row['city']} "
            f"({format_metric_value(biggest_swing_row['temperature difference'], ' C')})."
        )

    st.caption(
        f"Selected date: {selected_date.isoformat()}. "
        "Times shown below are each city's local 9:00 AM and 5:00 PM values."
    )

    table_tab, charts_tab, details_tab = st.tabs(["Comparison table", "Charts", "Details"])

    with table_tab:
        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config={
                "9:00 AM temp (C)": st.column_config.NumberColumn(format="%.1f"),
                "9:00 AM UV": st.column_config.NumberColumn(format="%.1f"),
                "5:00 PM temp (C)": st.column_config.NumberColumn(format="%.1f"),
                "5:00 PM UV": st.column_config.NumberColumn(format="%.1f"),
                "Temp change (C)": st.column_config.NumberColumn(format="%.1f"),
            },
        )

    temp_chart_df = make_chart_frame(comparison_df, "9am temperature", "5pm temperature")
    uv_chart_df = make_chart_frame(comparison_df, "9am UV index", "5pm UV index")

    with charts_tab:
        left_col, right_col = st.columns(2)

        with left_col:
            st.subheader("Temperature by city")
            st.bar_chart(temp_chart_df.rename(columns={"9am temperature": "9:00 AM", "5pm temperature": "5:00 PM"}), width="stretch")

        with right_col:
            st.subheader("UV index by city")
            st.bar_chart(uv_chart_df.rename(columns={"9am UV index": "9:00 AM", "5pm UV index": "5:00 PM"}), width="stretch")

    with details_tab:
        details_df = comparison_df[["city", "country", "timezone", "status"]].copy()
        st.dataframe(details_df, width="stretch", hide_index=True)
        if errors:
            st.markdown("**API request issues**")
            for error in errors:
                st.caption(error)

    st.caption(
        "This structure is ready to extend with more hourly fields such as rain, wind, or "
        "apparent temperature by updating HOURLY_VARIABLES and the extraction logic."
    )


if __name__ == "__main__":
    if not runtime.exists():
        print("This is a Streamlit app.")
        print("Run it from the project folder with:")
        print("  ./.venv/bin/streamlit run app.py")
        sys.exit(1)
    main()
