"""Build illustrative 1 h, 3 h, and 6 h Landiras spread scenarios."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import geopandas as gpd
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from shapely import union_all
from shapely.geometry.base import BaseGeometry


HORIZONS_HOURS = (1, 3, 6)
PROJECTED_CRS = "EPSG:2154"
COLORS = {1: "#2c7fb8", 3: "#f28e2b", 6: "#d62728"}


def buffer_to_target_area(
    geometry: BaseGeometry, target_area_m2: float
) -> tuple[BaseGeometry, float]:
    """Find an isotropic buffer whose area matches the requested scenario area."""
    if not geometry.is_valid or geometry.is_empty:
        raise ValueError("The source fire perimeter must be valid and non-empty")
    if target_area_m2 <= geometry.area:
        raise ValueError("Target area must be greater than the observed area")

    low, high = 0.0, 1.0
    while geometry.buffer(high, quad_segs=16).area < target_area_m2:
        high *= 2
        if high > 100_000:
            raise ValueError("Could not reach the target area with a finite buffer")

    for _ in range(60):
        middle = (low + high) / 2
        if geometry.buffer(middle, quad_segs=16).area < target_area_m2:
            low = middle
        else:
            high = middle

    distance_m = (low + high) / 2
    buffered = geometry.buffer(distance_m, quad_segs=16)
    if buffered.is_empty or not buffered.is_valid:
        raise ValueError("Buffering produced an invalid scenario geometry")
    return buffered, distance_m


def load_snapshots(reference_path: Path) -> list[dict[str, object]]:
    if not reference_path.is_file():
        raise FileNotFoundError(f"Reference GeoJSON not found: {reference_path}")
    reference = gpd.read_file(reference_path)
    required = {"product", "product_delivery_utc", "geometry"}
    missing = required.difference(reference.columns)
    if missing:
        raise ValueError(f"Reference GeoJSON is missing fields: {sorted(missing)}")
    if reference.crs is None:
        raise ValueError("Reference GeoJSON has no coordinate reference system")

    projected = reference.to_crs(PROJECTED_CRS)
    snapshots: list[dict[str, object]] = []
    for product, group in projected.groupby("product", sort=False):
        timestamps = pd.to_datetime(group["product_delivery_utc"], utc=True).unique()
        if len(timestamps) != 1:
            raise ValueError(f"Product {product} must have exactly one delivery time")
        geometry = union_all(group.geometry.to_list())
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError(f"Product {product} has an invalid burned-area geometry")
        snapshots.append(
            {
                "product": str(product),
                "delivered_at": pd.Timestamp(timestamps[0]),
                "geometry": geometry,
                "area_m2": float(geometry.area),
            }
        )

    snapshots.sort(key=lambda item: item["delivered_at"])
    if len(snapshots) < 2:
        raise ValueError("At least two dated burned-area snapshots are required")
    return snapshots


def load_weather_context(weather_path: Path, issue_time: pd.Timestamp) -> dict[str, object]:
    if not weather_path.is_file():
        raise FileNotFoundError(f"Weather JSON not found: {weather_path}")
    data = json.loads(weather_path.read_text(encoding="utf-8"))
    timezone_name = data.get("timezone")
    hourly = data.get("hourly")
    if not isinstance(timezone_name, str) or not isinstance(hourly, dict):
        raise ValueError("Weather JSON must include timezone and hourly data")

    fields = {
        "temperature_2m": "temperature_c",
        "relative_humidity_2m": "relative_humidity_pct",
        "wind_speed_10m": "wind_speed_m_s",
        "wind_direction_10m": "wind_direction_deg",
        "precipitation": "precipitation_mm",
    }
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise ValueError("Weather JSON has no hourly timestamps")
    if any(not isinstance(hourly.get(key), list) for key in fields):
        raise ValueError("Weather JSON is missing required hourly variables")
    if any(len(hourly[key]) != len(times) for key in fields):
        raise ValueError("Weather timestamps and hourly variables have different lengths")

    if all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in times
    ):
        utc_times = [
            datetime.fromtimestamp(float(value), tz=dt_timezone.utc)
            for value in times
        ]
        local_times = [
            value.astimezone(ZoneInfo(timezone_name)) for value in utc_times
        ]
        time_encoding = "unix_utc"
    elif all(isinstance(value, str) for value in times):
        offset_seconds = data.get("utc_offset_seconds")
        if not isinstance(offset_seconds, int) or isinstance(offset_seconds, bool):
            raise ValueError(
                "ISO weather timestamps require an integer utc_offset_seconds"
            )
        fixed_timezone = dt_timezone(timedelta(seconds=offset_seconds))
        local_times = []
        for value in times:
            local_time = datetime.fromisoformat(value)
            if local_time.tzinfo is None:
                local_time = local_time.replace(tzinfo=fixed_timezone)
            local_times.append(local_time)
        utc_times = [value.astimezone(dt_timezone.utc) for value in local_times]
        time_encoding = "iso8601_fixed_offset"
    else:
        raise ValueError("Weather timestamps must be all Unix seconds or all strings")

    issue_utc = issue_time.to_pydatetime().astimezone(dt_timezone.utc)
    offsets = [
        abs((value - issue_utc).total_seconds()) for value in utc_times
    ]
    index = min(range(len(offsets)), key=offsets.__getitem__)
    offset_minutes = offsets[index] / 60
    if offset_minutes > 30:
        raise ValueError(
            f"No hourly weather sample is close to issue time: "
            f"nearest is {offset_minutes:.1f} minutes away"
        )

    context: dict[str, object] = {
        "weather_time_local": local_times[index].isoformat(),
        "weather_time_utc": utc_times[index].isoformat().replace("+00:00", "Z"),
        "weather_timezone": timezone_name,
        "weather_time_encoding": time_encoding,
        "weather_time_offset_minutes": round(offset_minutes, 1),
        "weather_used_in_geometry": False,
    }
    for source_key, output_key in fields.items():
        value = hourly[source_key][index]
        if value is None:
            raise ValueError(f"Weather value {source_key} is missing at issue time")
        context[output_key] = float(value)
    return context


def build_scenarios(
    reference_path: Path, weather_path: Path, output_dir: Path
) -> tuple[Path, Path, Path]:
    snapshots = load_snapshots(reference_path)
    previous, latest = snapshots[-2], snapshots[-1]
    previous_time = previous["delivered_at"]
    issue_time = latest["delivered_at"]
    elapsed_hours = (issue_time - previous_time).total_seconds() / 3600
    area_change_m2 = latest["area_m2"] - previous["area_m2"]
    if elapsed_hours <= 0:
        raise ValueError("Burned-area snapshots must be in chronological order")
    if area_change_m2 <= 0:
        raise ValueError(
            "The latest mapped area did not increase; a positive-growth scenario "
            "cannot be derived from these snapshots"
        )

    mapped_growth_rate_ha_per_hour = area_change_m2 / 10_000 / elapsed_hours
    observed_geometry = latest["geometry"]
    weather = load_weather_context(weather_path, issue_time)
    records: list[dict[str, object]] = []
    geometries: list[BaseGeometry] = []

    for horizon in HORIZONS_HOURS:
        target_area_m2 = latest["area_m2"] + area_change_m2 * horizon / elapsed_hours
        geometry, distance_m = buffer_to_target_area(
            observed_geometry, target_area_m2
        )
        scenario_time = issue_time + pd.Timedelta(hours=horizon)
        records.append(
            {
                "scenario": "isotropic_area_growth_extrapolation",
                "source_product": latest["product"],
                "source_snapshot_utc": issue_time.isoformat().replace("+00:00", "Z"),
                "scenario_time_utc": scenario_time.isoformat().replace("+00:00", "Z"),
                "horizon_hours": horizon,
                "method": "linear latest mapped-area growth rate; isotropic buffer",
                "mapped_area_ha": latest["area_m2"] / 10_000,
                "mapped_area_growth_ha_per_hour": mapped_growth_rate_ha_per_hour,
                "projected_area_ha": target_area_m2 / 10_000,
                "buffer_distance_m": distance_m,
                "growth_interval_hours": elapsed_hours,
                "scenario_is_validated": False,
                **weather,
            }
        )
        geometries.append(geometry)

    scenarios = gpd.GeoDataFrame(records, geometry=geometries, crs=PROJECTED_CRS)
    output_dir.mkdir(parents=True, exist_ok=True)
    geojson_path = output_dir / "landiras_scenarios.geojson"
    csv_path = output_dir / "landiras_scenarios_summary.csv"
    plot_path = output_dir / "landiras_scenarios.png"
    scenarios.to_crs("EPSG:4326").to_file(geojson_path, driver="GeoJSON", index=False)
    scenarios.drop(columns="geometry").to_csv(csv_path, index=False)
    plot_scenarios(reference_path, scenarios, plot_path)

    print(
        f"Mapped-area growth rate: {mapped_growth_rate_ha_per_hour:.2f} ha/hour "
        f"over {elapsed_hours:.2f} hours"
    )
    for record in records:
        print(
            f"+{record['horizon_hours']} h: "
            f"{record['projected_area_ha']:.2f} ha, "
            f"isotropic buffer {record['buffer_distance_m']:.1f} m"
        )
    print(
        f"Wrote {geojson_path}, {csv_path}, and {plot_path}. "
        "These outputs are exploratory scenarios, not validated forecasts."
    )
    return geojson_path, csv_path, plot_path


def plot_scenarios(
    reference_path: Path, scenarios: gpd.GeoDataFrame, output_path: Path
) -> None:
    reference = gpd.read_file(reference_path).to_crs(PROJECTED_CRS)
    latest_time = scenarios.iloc[0]["source_snapshot_utc"]
    latest = reference.loc[
        reference["product_delivery_utc"].map(
            lambda value: pd.Timestamp(value).tz_convert("UTC").isoformat().replace(
                "+00:00", "Z"
            )
        )
        == latest_time
    ]
    if latest.empty:
        raise ValueError("Could not match the scenario start time to a reference")

    fig, ax = plt.subplots(figsize=(9, 8))
    latest.plot(ax=ax, color="#555555", edgecolor="#222222", alpha=0.45)
    for horizon in sorted(HORIZONS_HOURS, reverse=True):
        scenario = scenarios.loc[scenarios["horizon_hours"] == horizon]
        scenario.boundary.plot(
            ax=ax, color=COLORS[horizon], linewidth=1.8, linestyle="--"
        )

    handles = [
        Line2D([0], [0], color="#222222", linewidth=5, label="Dernier contour observé"),
        *[
            Line2D(
                [0],
                [0],
                color=COLORS[horizon],
                linewidth=1.8,
                linestyle="--",
                label=f"Scénario +{horizon} h",
            )
            for horizon in HORIZONS_HOURS
        ],
    ]
    ax.legend(handles=handles, loc="best")
    ax.set_title("Landiras — scénarios exploratoires d'expansion isotrope")
    ax.set_xlabel("Lambert-93 easting (m)")
    ax.set_ylabel("Lambert-93 northing (m)")
    ax.set_aspect("equal")
    ax.grid(alpha=0.2)
    fig.text(
        0.5,
        0.02,
        "Extrapolation linéaire du dernier accroissement de surface ; "
        "météo jointe comme contexte, sans effet sur la géométrie. "
        "Ce n'est pas une prévision validée.",
        ha="center",
        fontsize=9,
        wrap=True,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference",
        type=Path,
        default=Path("data/processed/landiras_progression.geojson"),
    )
    parser.add_argument(
        "--weather",
        type=Path,
        default=Path(
            "data/raw/weather/landiras_era5_hourly_20220716_18_utc.json"
        ),
    )
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    build_scenarios(args.reference, args.weather, args.output_dir)


if __name__ == "__main__":
    main()
