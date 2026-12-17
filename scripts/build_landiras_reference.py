"""Build a timestamped reference layer from Copernicus EMSR592 archives."""

from __future__ import annotations

import argparse
import csv
import tempfile
from pathlib import Path
from zipfile import ZipFile

import geopandas as gpd
import pandas as pd
from shapely import make_valid


PRODUCTS = (
    (
        "EMSR592_AOI01_FEP_PRODUCT_r1_RTP01_v1_vector.zip",
        "first_estimate",
        "2022-07-16T19:23:29Z",
    ),
    (
        "EMSR592_AOI01_DEL_PRODUCT_r1_RTP01_v1_vector.zip",
        "delineation",
        "2022-07-17T17:37:44Z",
    ),
    (
        "EMSR592_AOI01_DEL_MONIT01_r1_RTP01_v1_vector.zip",
        "delineation_monitor_01",
        "2022-07-18T18:11:58Z",
    ),
)


def extract_burned_area_layer(archive: Path, destination: Path) -> Path:
    with ZipFile(archive) as source:
        members = source.namelist()
        if any(
            name.startswith(("/", "\\"))
            or ".." in Path(name.replace("\\", "/")).parts
            for name in members
        ):
            raise ValueError(f"Unsafe path found in archive: {archive}")
        shapefiles = [
            name
            for name in members
            if name.endswith("_observedEventA_r1_v1.shp")
        ]
        if len(shapefiles) != 1:
            raise ValueError(
                f"Expected one observed-event polygon layer in {archive}, "
                f"found {len(shapefiles)}"
            )
        shapefile = shapefiles[0]
        basename = Path(shapefile).stem
        sidecars = [
            name
            for name in members
            if Path(name).stem == basename
        ]
        for member in sidecars:
            source.extract(member, destination)
    return destination / shapefile


def build_reference(raw_dir: Path, processed_dir: Path) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    records: list[gpd.GeoDataFrame] = []
    summary_rows: list[dict[str, object]] = []

    for archive_name, product, delivered_at in PRODUCTS:
        archive = raw_dir / archive_name
        if not archive.is_file():
            raise FileNotFoundError(f"Required Copernicus archive not found: {archive}")
        with tempfile.TemporaryDirectory() as temp:
            layer_path = extract_burned_area_layer(archive, Path(temp))
            events = gpd.read_file(layer_path)

        if events.crs is None:
            raise ValueError(f"CRS missing from {archive_name}")
        if "notation" not in events.columns or "area" not in events.columns:
            raise ValueError(f"Expected event attributes missing from {archive_name}")
        burned = events.loc[events["notation"] == "Burnt area"].copy()
        if burned.empty:
            raise ValueError(f"No burnt-area polygons found in {archive_name}")

        if burned.geometry.is_empty.any():
            raise ValueError(f"Empty geometry in {archive_name}")
        invalid = ~burned.geometry.is_valid
        if invalid.any():
            repaired = burned.loc[invalid, "geometry"].map(make_valid)
            if not repaired.is_valid.all() or repaired.is_empty.any():
                raise ValueError(f"Could not repair invalid geometry in {archive_name}")
            burned.loc[invalid, "geometry"] = repaired
            print(f"Repaired {int(invalid.sum())} invalid polygon(s) in {archive_name}")
        area_ha = burned.to_crs("EPSG:2154").geometry.area / 10_000
        area_attribute_sum = float(burned["area"].sum())
        geometry_area_sum = float(area_ha.sum())
        if abs(area_attribute_sum - geometry_area_sum) > max(
            25.0, geometry_area_sum * 0.02
        ):
            raise ValueError(
                f"Area attribute and projected geometry disagree in {archive_name}"
            )

        burned = burned.to_crs("EPSG:4326")
        burned["area_geom_ha"] = area_ha.to_numpy()
        burned["product"] = product
        burned["product_delivery_utc"] = delivered_at
        burned["source_archive"] = archive_name
        records.append(burned)
        summary_rows.append(
            {
                "product": product,
                "product_delivery_utc": delivered_at,
                "feature_count": len(burned),
                "geometry_area_ha": round(geometry_area_sum, 2),
                "source_area_attribute_sum": round(area_attribute_sum, 2),
                "source_crs": str(events.crs),
                "output_crs": "EPSG:4326",
            }
        )

    combined = gpd.GeoDataFrame(
        pd.concat(records, ignore_index=True), crs="EPSG:4326"
    )
    geojson_path = processed_dir / "landiras_progression.geojson"
    summary_path = processed_dir / "landiras_progression_summary.csv"
    combined.to_file(geojson_path, driver="GeoJSON", index=False)
    with summary_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(summary_rows[0]))
        writer.writeheader()
        writer.writerows(summary_rows)

    for row in summary_rows:
        print(
            f"{row['product_delivery_utc']}: "
            f"{row['feature_count']} polygons, "
            f"{row['geometry_area_ha']} ha"
        )
    print(f"Wrote {geojson_path} and {summary_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw-dir", type=Path, default=Path("data/raw/copernicus_emsr592")
    )
    parser.add_argument(
        "--processed-dir", type=Path, default=Path("data/processed")
    )
    args = parser.parse_args()
    build_reference(args.raw_dir, args.processed_dir)


if __name__ == "__main__":
    main()
