# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import json
import tempfile
import unittest
from pathlib import Path

from hvv_display.config import ConfigError, load_config


class ConfigTest(unittest.TestCase):
    def write_config(self, raw: dict, directory: str) -> Path:
        path = Path(directory) / "config.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        return path

    def test_example_config_is_valid(self) -> None:
        config = load_config("config.example.json")
        self.assertEqual(config.api.refresh_seconds, 15)
        self.assertEqual(
            [route.line for route in config.stations[0].routes],
            ["186", "184", "384"],
        )
        self.assertEqual(
            [station.station_id for station in config.stations],
            ["Master:82039", "Master:82015"],
        )
        self.assertEqual([station.label for station in config.stations], ["W", "R"])
        self.assertFalse(config.night_shutdown.enabled)
        self.assertEqual(config.night_shutdown.start.strftime("%H:%M"), "21:00")
        self.assertEqual(config.night_shutdown.end.strftime("%H:%M"), "06:30")
        self.assertEqual(config.display.time_mode, "countdown")
        self.assertEqual(config.display.minute_unit, "min")
        self.assertTrue(config.display.show_station_label)

    def test_refresh_below_limit_is_rejected(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["api"]["refresh_seconds"] = 5
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConfigError):
                load_config(self.write_config(raw, directory))

    def test_geofox_url_must_use_official_https_endpoint(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        invalid_urls = (
            "http://gti.geofox.de/gti/public",
            "https://example.test/gti/public",
            "https://user:secret@gti.geofox.de/gti/public",
            "https://gti.geofox.de:444/gti/public",
            "https://gti.geofox.de/gti/public?debug=true",
            "https://gti.geofox.de/gti/public#fragment",
            "https://gti.geofox.de:invalid/gti/public",
        )
        for invalid_url in invalid_urls:
            with self.subTest(base_url=invalid_url):
                raw = json.loads(json.dumps(original))
                raw["api"]["base_url"] = invalid_url
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(ConfigError, "api.base_url"):
                        load_config(self.write_config(raw, directory))

    def test_visible_departure_limit_is_rejected_outside_display_capacity(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        for invalid_value in (0, 6):
            with self.subTest(max_departures=invalid_value):
                raw = json.loads(json.dumps(original))
                raw["api"]["max_departures"] = invalid_value
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaises(ConfigError):
                        load_config(self.write_config(raw, directory))

    def test_invalid_rotation_is_rejected(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["display"]["rotate"] = 4
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConfigError):
                load_config(self.write_config(raw, directory))

    def test_empty_station_list_is_rejected(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["stations"] = []
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ConfigError):
                load_config(self.write_config(raw, directory))

    def test_duplicate_station_labels_are_rejected(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["stations"][1]["label"] = raw["stations"][0]["label"]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "eindeutig"):
                load_config(self.write_config(raw, directory))

    def test_string_boolean_is_rejected(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["display"]["bgr"] = "false"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "true oder false"):
                load_config(self.write_config(raw, directory))

        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["display"]["show_station_label"] = "false"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "true oder false"):
                load_config(self.write_config(raw, directory))

    def test_missing_file_and_invalid_json_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            with self.assertRaisesRegex(ConfigError, "nicht gefunden"):
                load_config(missing)

            invalid = Path(directory) / "invalid.json"
            invalid.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "Ungültiges JSON"):
                load_config(invalid)

    def test_root_sections_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for raw in ({}, [], {"api": {}, "display": {}}):
                with self.subTest(raw=raw):
                    with self.assertRaisesRegex(ConfigError, "benötigt"):
                        load_config(self.write_config(raw, directory))

    def test_required_nested_fields_are_rejected(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        mutations = (
            lambda raw: raw["api"].pop("base_url"),
            lambda raw: raw["stations"][0].pop("name"),
            lambda raw: raw["stations"][0]["routes"][0].pop("line"),
            lambda raw: raw["stations"][0]["routes"][0].pop("destination"),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                raw = json.loads(json.dumps(original))
                mutate(raw)
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(ConfigError, "Pflichtfeld"):
                        load_config(self.write_config(raw, directory))

    def test_non_positive_numeric_values_are_rejected(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        cases = (
            ("api", "request_timeout_seconds"),
            ("api", "max_time_offset_minutes"),
            ("api", "max_stale_age_minutes"),
            ("display", "bus_speed_hz"),
        )
        for section, field in cases:
            with self.subTest(field=f"{section}.{field}"):
                raw = json.loads(json.dumps(original))
                raw[section][field] = 0
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(ConfigError, "größer als 0"):
                        load_config(self.write_config(raw, directory))

    def test_multimodal_line_route_can_omit_destination(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["stations"][0]["routes"] = [
            {"line": "U2", "line_id": "line:U2", "product": "UBAHN"}
        ]
        with tempfile.TemporaryDirectory() as directory:
            config = load_config(self.write_config(raw, directory))
        route = config.stations[0].routes[0]
        self.assertEqual(route.line, "U2")
        self.assertEqual(route.destination, "")
        self.assertEqual(route.line_id, "line:U2")
        self.assertEqual(route.product, "UBAHN")

        raw["stations"][0]["routes"] = [{"line": "", "destination": ""}]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "destination oder line_id"):
                load_config(self.write_config(raw, directory))

        raw["stations"][0]["routes"] = [None]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "muss Objekte enthalten"):
                load_config(self.write_config(raw, directory))

    def test_station_label_length_and_empty_routes_are_rejected(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        for label in (" ", "LANG"):
            with self.subTest(label=label):
                raw = json.loads(json.dumps(original))
                raw["stations"][0]["label"] = label
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(ConfigError, "1 und 3"):
                        load_config(self.write_config(raw, directory))

        raw = json.loads(json.dumps(original))
        raw["stations"][0]["routes"] = []
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "darf nicht leer"):
                load_config(self.write_config(raw, directory))

    def test_line_filter_route_round_trips_and_rejects_invalid_modes(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        raw["stations"][0]["routes"] = [
            {
                "line": "U2",
                "line_id": "line:U2",
                "filter_mode": "destination",
                "filter_station_ids": ["Master:2"],
                "destination": "Niendorf Markt",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            route = load_config(self.write_config(raw, directory)).stations[0].routes[0]
        self.assertEqual(route.filter_mode, "destination")
        self.assertEqual(route.filter_station_ids, ("Master:2",))

        empty_filter = json.loads(json.dumps(raw))
        empty_filter["stations"][0]["routes"][0]["filter_mode"] = ""
        empty_filter["stations"][0]["routes"][0]["filter_station_ids"] = []
        with tempfile.TemporaryDirectory() as directory:
            route = load_config(
                self.write_config(empty_filter, directory)
            ).stations[0].routes[0]
        self.assertIsNone(route.filter_mode)

        raw["stations"][0]["routes"][0]["filter_mode"] = "unknown"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "filter_mode"):
                load_config(self.write_config(raw, directory))

        raw["stations"][0]["routes"][0]["filter_mode"] = None
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "filter_mode"):
                load_config(self.write_config(raw, directory))

        for field_value, message in (
            ("not-a-list", "filter_station_ids muss eine Liste sein"),
            (["Master:2"] * 201, "enthält zu viele Haltestellen"),
        ):
            invalid = json.loads(json.dumps(raw))
            invalid["stations"][0]["routes"][0]["filter_mode"] = "destination"
            invalid["stations"][0]["routes"][0]["filter_station_ids"] = field_value
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ConfigError, message):
                    load_config(self.write_config(invalid, directory))

        invalid = json.loads(json.dumps(raw))
        invalid["stations"][0]["routes"][0]["filter_mode"] = "destination"
        invalid["stations"][0]["routes"][0]["filter_station_ids"] = []
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "muss für einen Filter"):
                load_config(self.write_config(invalid, directory))

    def test_optional_values_use_defaults(self) -> None:
        raw = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        for field in (
            "version",
            "refresh_seconds",
            "request_timeout_seconds",
            "max_departures",
            "max_time_offset_minutes",
            "max_stale_age_minutes",
        ):
            raw["api"].pop(field, None)
        for field in (
            "spi_port",
            "spi_device",
            "gpio_dc",
            "gpio_reset",
            "rotate",
            "bus_speed_hz",
            "bgr",
            "show_station_label",
            "time_mode",
            "minute_unit",
        ):
            raw["display"].pop(field, None)
        raw["stations"][0].pop("label")
        raw["stations"][0].pop("city")
        raw.pop("night_shutdown")
        with tempfile.TemporaryDirectory() as directory:
            config = load_config(self.write_config(raw, directory))
        self.assertEqual(config.api.version, 63)
        self.assertEqual(config.api.max_stale_age_minutes, 5)
        self.assertEqual(config.display.bus_speed_hz, 16_000_000)
        self.assertEqual(config.display.time_mode, "countdown")
        self.assertEqual(config.display.minute_unit, "min")
        self.assertTrue(config.display.show_station_label)
        self.assertEqual(config.stations[0].label, "W")
        self.assertEqual(config.stations[0].city, "Hamburg")
        self.assertFalse(config.night_shutdown.enabled)
        self.assertEqual(config.night_shutdown.start.strftime("%H:%M"), "21:00")
        self.assertEqual(config.night_shutdown.end.strftime("%H:%M"), "06:30")

    def test_night_shutdown_configuration_is_validated(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        mutations = (
            ("enabled", "yes", "true oder false"),
            ("start", "later", "HH:MM"),
            ("start", "6:30", "HH:MM"),
            ("start", "06:30:00", "HH:MM"),
            ("end", "25:00", "HH:MM"),
            ("end", "21:00", "verschieden"),
        )
        for field, value, message in mutations:
            with self.subTest(field=field, value=value):
                raw = json.loads(json.dumps(original))
                raw["night_shutdown"][field] = value
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(ConfigError, message):
                        load_config(self.write_config(raw, directory))

    def test_time_display_enums_are_validated(self) -> None:
        original = json.loads(Path("config.example.json").read_text(encoding="utf-8"))
        for field, value, message in (
            ("time_mode", "clock", "time_mode"),
            ("minute_unit", "minutes", "minute_unit"),
        ):
            raw = json.loads(json.dumps(original))
            raw["display"][field] = value
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ConfigError, message):
                    load_config(self.write_config(raw, directory))


if __name__ == "__main__":
    unittest.main()
