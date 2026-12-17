"""Plot Copernicus burned-area snapshots and their mapped area totals."""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D


COLORS = {
    "first_estimate": "#e6ab02",
    "delineation": "#d95f02",
    "delineation_monitor_01": "#a50f15",
}
LABELS = {
    "first_estimate": "Première estimation",
    "delineation": "Délimitation",
    "delineation_monitor_01": "Suivi 01",
}


def plot_progression(
    geojson_path: Path, summary_path: Path, output_path: Path
) -> None:
    areas = gpd.read_file(geojson_path).to_crs("EPSG:2154")
    summary = pd.read_csv(summary_path, parse_dates=["product_delivery_utc"])
    if areas.empty or summary.empty:
        raise ValueError("No burned-area features or summary rows to plot")

    fig, (map_ax, area_ax) = plt.subplots(
        1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1.25, 1]}
    )
    for product, group in areas.groupby("product", sort=False):
        group.plot(
            ax=map_ax,
            color=COLORS[product],
            edgecolor=COLORS[product],
            alpha=0.28,
            linewidth=0.8,
        )
    handles = [
        Line2D(
            [0],
            [0],
            color=COLORS[product],
            marker="s",
            linestyle="",
            label=LABELS[product],
        )
        for product in COLORS
        if product in set(areas["product"])
    ]
    map_ax.legend(handles=handles, loc="best")
    map_ax.set_title("Landiras — contours Copernicus EMSR592")
    map_ax.set_xlabel("Lambert-93 easting (m)")
    map_ax.set_ylabel("Lambert-93 northing (m)")
    map_ax.set_aspect("equal")
    map_ax.grid(alpha=0.2)

    summary = summary.sort_values("product_delivery_utc")
    times = pd.to_datetime(summary["product_delivery_utc"], utc=True)
    area_ax.plot(
        times,
        summary["geometry_area_ha"],
        marker="o",
        color="#a50f15",
    )
    for time, area in zip(times, summary["geometry_area_ha"]):
        area_ax.annotate(
            f"{area:,.0f} ha",
            (time, area),
            xytext=(5, 6),
            textcoords="offset points",
        )
    area_ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=mdates.UTC))
    area_ax.set_xticks(times)
    area_ax.set_title("Aire cartographiée par produit")
    area_ax.set_xlabel("Livraison du produit (UTC)")
    area_ax.set_ylabel("Aire brûlée estimée (ha)")
    area_ax.grid(alpha=0.25)
    area_ax.margins(x=0.2, y=0.1)
    fig.suptitle(
        "Les intervalles de livraison sont quotidiens : "
        "ils ne valident pas des horizons de 1, 3 ou 6 heures",
        fontsize=11,
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--geojson", type=Path, default=Path("data/processed/landiras_progression.geojson")
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("data/processed/landiras_progression_summary.csv"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/processed/landiras_progression.png")
    )
    args = parser.parse_args()
    plot_progression(args.geojson, args.summary, args.output)


if __name__ == "__main__":
    main()
