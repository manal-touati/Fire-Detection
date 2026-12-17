"""Download public Copernicus map products and hourly ERA5 context for Landiras."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from zipfile import ZipFile, is_zipfile


COPERNICUS_BASE = (
    "https://cems-mapping-website.s3.eu-west-1.amazonaws.com/"
    "static/activations/EMSR592/"
)
COPERNICUS_FILES = {
    "EMSR592_AOI01_FEP_PRODUCT_r1_RTP01_v1_vector.zip":
        "A1046EE949CD73F00298A364A1513738681937B8A70DFB7619777DB91A3CD78C",
    "EMSR592_AOI01_DEL_PRODUCT_r1_RTP01_v1_vector.zip":
        "8891A611DEE603A431B67E82AB86DC6FCD53432E0C3342F359A269CCB48537A2",
    "EMSR592_AOI01_DEL_MONIT01_r1_RTP01_v1_vector.zip":
        "1CDD9FB55163744906CE3E338A5D7C50C164D32AF8D2D13FBE0FA68DDA47A749",
}
WEATHER_FILENAME = "landiras_era5_hourly_20220716_18_utc.json"
WEATHER_PARAMETERS = {
    "latitude": "44.526",
    "longitude": "-0.507",
    "start_date": "2022-07-16",
    "end_date": "2022-07-18",
    "hourly": (
        "temperature_2m,relative_humidity_2m,wind_speed_10m,"
        "wind_direction_10m,precipitation"
    ),
    "models": "era5",
    "wind_speed_unit": "ms",
    "timezone": "Europe/Paris",
    "timeformat": "unixtime",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def download_asset(url: str, destination: Path, expected_sha256: str | None) -> str:
    if destination.exists():
        actual = sha256_file(destination)
        if expected_sha256 is not None and actual != expected_sha256:
            raise ValueError(f"Existing file checksum does not match: {destination}")
        print(f"Already present: {destination}")
        return actual

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    try:
        with urlopen(url, timeout=90) as response, temporary.open("wb") as output:
            if response.status != 200:
                raise URLError(f"Unexpected HTTP status {response.status} for {url}")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
        actual = sha256_file(temporary)
        if expected_sha256 is not None and actual != expected_sha256:
            raise ValueError(
                f"Checksum mismatch for {destination.name}: expected "
                f"{expected_sha256}, received {actual}"
            )
        temporary.replace(destination)
        print(f"Downloaded {destination} SHA256={actual}")
        return actual
    finally:
        if temporary.exists():
            temporary.unlink()


def validate_archive(path: Path) -> None:
    if not is_zipfile(path):
        raise ValueError(f"Downloaded Copernicus file is not a ZIP archive: {path}")
    with ZipFile(path) as archive:
        names = archive.namelist()
        if any(
            name.startswith(("/", "\\"))
            or ".." in Path(name.replace("\\", "/")).parts
            for name in names
        ):
            raise ValueError(f"Unsafe path found in Copernicus archive: {path}")
        if not any(name.endswith("_observedEventA_r1_v1.shp") for name in names):
            raise ValueError(f"Burned-area polygon layer missing from {path}")


def validate_weather(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if data.get("timezone") != "Europe/Paris" or len(times) != 72:
        raise ValueError(f"Unexpected weather time coverage in {path}")
    if any(
        not isinstance(value, (int, float)) or isinstance(value, bool)
        for value in times
    ):
        raise ValueError(f"Expected UTC Unix timestamps in {path}")
    if times != sorted(times):
        raise ValueError(f"Weather timestamps are not increasing in {path}")
    required = set(WEATHER_PARAMETERS["hourly"].split(","))
    if not required.issubset(hourly):
        raise ValueError(f"Expected hourly variables missing from {path}")


def download_inputs(raw_dir: Path) -> None:
    copernicus_dir = raw_dir / "copernicus_emsr592"
    for filename, expected_sha256 in COPERNICUS_FILES.items():
        archive = copernicus_dir / filename
        download_asset(
            COPERNICUS_BASE + filename,
            archive,
            expected_sha256,
        )
        validate_archive(archive)

    weather_url = (
        "https://archive-api.open-meteo.com/v1/archive?"
        + urlencode(WEATHER_PARAMETERS)
    )
    weather_path = raw_dir / "weather" / WEATHER_FILENAME
    download_asset(weather_url, weather_path, expected_sha256=None)
    validate_weather(weather_path)
    print(f"Validated hourly weather response: {weather_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    download_inputs(args.raw_dir)


if __name__ == "__main__":
    main()
