import unittest

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from shapely.geometry import box

from scripts.build_landiras_scenarios import (
    buffer_to_target_area,
    load_weather_context,
)


class BufferToTargetAreaTests(unittest.TestCase):
    def test_buffer_reaches_requested_area(self) -> None:
        source = box(0, 0, 100, 100)
        target_area = 15_000

        scenario, distance_m = buffer_to_target_area(source, target_area)

        self.assertGreater(distance_m, 0)
        self.assertAlmostEqual(scenario.area, target_area, delta=0.1)
        self.assertTrue(scenario.is_valid)

    def test_rejects_non_expanding_target(self) -> None:
        source = box(0, 0, 100, 100)

        with self.assertRaisesRegex(ValueError, "greater than the observed area"):
            buffer_to_target_area(source, source.area)


class WeatherTimeAlignmentTests(unittest.TestCase):
    def test_unix_weather_time_uses_historical_daylight_saving(self) -> None:
        issue_time = pd.Timestamp("2022-07-18T18:11:58Z")
        sample_time = datetime(2022, 7, 18, 18, tzinfo=timezone.utc)
        weather = {
            "timezone": "Europe/Paris",
            "utc_offset_seconds": 3600,
            "hourly": {
                "time": [int(sample_time.timestamp())],
                "temperature_2m": [39.5],
                "relative_humidity_2m": [19],
                "wind_speed_10m": [5.2],
                "wind_direction_10m": [104],
                "precipitation": [0],
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.json"
            path.write_text(json.dumps(weather), encoding="utf-8")
            context = load_weather_context(path, issue_time)

        self.assertEqual(context["weather_time_utc"], "2022-07-18T18:00:00Z")
        self.assertEqual(
            context["weather_time_local"], "2022-07-18T20:00:00+02:00"
        )
        self.assertEqual(context["weather_time_offset_minutes"], 12.0)

    def test_iso_weather_time_uses_response_fixed_offset(self) -> None:
        issue_time = pd.Timestamp("2022-07-18T18:11:58Z")
        weather = {
            "timezone": "Europe/Paris",
            "utc_offset_seconds": 3600,
            "hourly": {
                "time": ["2022-07-18T19:00"],
                "temperature_2m": [39.5],
                "relative_humidity_2m": [19],
                "wind_speed_10m": [5.2],
                "wind_direction_10m": [104],
                "precipitation": [0],
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.json"
            path.write_text(json.dumps(weather), encoding="utf-8")
            context = load_weather_context(path, issue_time)

        self.assertEqual(context["weather_time_utc"], "2022-07-18T18:00:00Z")
        self.assertEqual(
            context["weather_time_local"], "2022-07-18T19:00:00+01:00"
        )


if __name__ == "__main__":
    unittest.main()
