# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import importlib
import json
import sys
import unittest
from argparse import Namespace
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from PIL import Image

from hvv_display.config import ConfigError, load_config
from hvv_display.departure_cache import DepartureCache, departure_source
from hvv_display.geofox import HAMBURG_TZ, GeofoxError
from hvv_display.hardware import Ili9341Display
from hvv_display.main import (
    MAX_REFRESH_BACKOFF_SECONDS,
    _arguments,
    departures_for_display,
    log_success,
    main,
    refresh_delay,
    run,
    update_board,
)
from hvv_display.models import Departure


class MainTest(unittest.TestCase):
    def test_cold_boot_waits_for_clock_before_restoring_cache_and_fetching(self):
        handlers = []
        snapshots = []
        elapsed = 0.0

        def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds

        def publish(**values):
            if "clock_synchronized" in values:
                snapshots.append(values)
                if len(snapshots) == 3:
                    handlers[0](15, None)

        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json", cache=str(Path(directory) / "stations"),
                once=False, output=str(Path(directory) / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.HealthPublisher") as health,
                patch("hvv_display.main.DepartureCache") as cache,
                patch("hvv_display.main.GeofoxClient") as client,
                patch("hvv_display.main.resolve_stations", return_value=()),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    side_effect=[False, False, True],
                ) as sync,
                patch("hvv_display.main.wifi_connected", return_value=False),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _, handler: handlers.append(handler),
                ),
                patch("hvv_display.main.time.monotonic", side_effect=lambda: elapsed),
                patch("hvv_display.main.time.sleep", side_effect=sleep),
            ):
                def load(*_args, **_kwargs):
                    self.assertEqual(sync.call_count, 3)
                    return None

                def fetch(*_args, **_kwargs):
                    self.assertEqual(sync.call_count, 3)
                    return []

                cache.return_value.load.side_effect = load
                client.return_value.departure_list.side_effect = fetch
                health.return_value.publish.side_effect = publish
                self.assertEqual(run(), 0)
            self.assertEqual(
                [value["clock_synchronized"] for value in snapshots[:3]],
                [False, False, True],
            )
            cache.return_value.load.assert_called_once()
            client.return_value.departure_list.assert_called_once()

    def test_package_entrypoint_is_importable(self) -> None:
        self.assertIsNotNone(importlib.import_module("hvv_display.__main__"))

    def test_arguments_support_environment_defaults_and_flags(self) -> None:
        with (
            patch.dict(
                "os.environ",
                {
                    "HVV_CONFIG": "custom.json",
                    "HVV_STATION_CACHE": "custom-cache.json",
                    "HVV_DEPARTURE_CACHE": "custom-departures.json",
                },
            ),
            patch.object(
                sys,
                "argv",
                ["hvv-anzeiger", "--once", "--output", "board.png"],
            ),
        ):
            arguments = _arguments()
        self.assertEqual(arguments.config, "custom.json")
        self.assertEqual(arguments.cache, "custom-cache.json")
        self.assertEqual(arguments.departure_cache, "custom-departures.json")
        self.assertTrue(arguments.once)
        self.assertEqual(arguments.output, "board.png")

    def test_normal_refresh_interval_is_used_after_success(self) -> None:
        self.assertEqual(refresh_delay(15, 0), 15)

    def test_failures_use_bounded_exponential_backoff(self) -> None:
        self.assertEqual(refresh_delay(15, 1), 30)
        self.assertEqual(refresh_delay(15, 2), 60)
        self.assertEqual(refresh_delay(15, 3), 120)
        self.assertEqual(refresh_delay(15, 20), MAX_REFRESH_BACKOFF_SECONDS)
        self.assertEqual(refresh_delay(15, 1, retry_after_seconds=600), 600)

    def test_success_is_logged_as_info_at_most_hourly(self) -> None:
        with self.assertLogs("hvv_display.main", level="DEBUG") as logs:
            heartbeat = log_success(
                3,
                now_monotonic=10,
                previous_heartbeat_at=None,
            )
            unchanged = log_success(
                4,
                now_monotonic=20,
                previous_heartbeat_at=heartbeat,
            )
            refreshed = log_success(
                5,
                now_monotonic=3610,
                previous_heartbeat_at=unchanged,
            )
        self.assertEqual(heartbeat, 10)
        self.assertEqual(unchanged, 10)
        self.assertEqual(refreshed, 3610)
        self.assertEqual(
            [entry.split(":")[0] for entry in logs.output],
            ["INFO", "DEBUG", "INFO"],
        )

    def test_stale_departures_expire_after_configured_age(self) -> None:
        now = datetime(2026, 7, 27, 12, 10, tzinfo=HAMBURG_TZ)
        departure = Departure("21", "Ziel", now + timedelta(minutes=2))
        self.assertEqual(
            departures_for_display(
                [departure],
                now=now,
                last_updated=now - timedelta(minutes=4, seconds=59),
                stale=True,
                max_stale_age_minutes=5,
            ),
            [departure],
        )
        self.assertEqual(
            departures_for_display(
                [departure],
                now=now,
                last_updated=now - timedelta(minutes=5),
                stale=True,
                max_stale_age_minutes=5,
            ),
            [],
        )
        self.assertEqual(
            departures_for_display(
                [departure],
                now=now,
                last_updated=None,
                stale=True,
                max_stale_age_minutes=5,
            ),
            [],
        )
        self.assertEqual(
            departures_for_display(
                [departure],
                now=now,
                last_updated=now - timedelta(hours=1),
                stale=False,
                max_stale_age_minutes=5,
            ),
            [departure],
        )

    def test_once_mode_renders_a_complete_successful_cycle(self) -> None:
        config = load_config("config.example.json")
        now = datetime.now(HAMBURG_TZ)

        class SuccessfulClient:
            def departure_list(self, *_args, **_kwargs):
                return [
                    Departure(
                        "21",
                        "U Niendorf Nord",
                        now + timedelta(minutes=3),
                        station_label="R",
                    )
                ]

        with TemporaryDirectory() as directory:
            output = Path(directory) / "board.png"
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=str(output),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=SuccessfulClient()),
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch("hvv_display.main.signal.signal"),
            ):
                result = run()

            self.assertEqual(result, 0)
            self.assertTrue(output.is_file())

    def test_once_mode_renders_stale_state_after_api_failure(self) -> None:
        config = load_config("config.example.json")

        class FailingClient:
            def departure_list(self, *_args, **_kwargs):
                raise GeofoxError("vorübergehend nicht erreichbar")

        with TemporaryDirectory() as directory:
            output = Path(directory) / "board.png"
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=str(output),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=FailingClient()),
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch("hvv_display.main.signal.signal"),
            ):
                result = run()

            self.assertEqual(result, 1)
            self.assertTrue(output.is_file())

    def test_restart_uses_signed_cache_after_geofox_failure_without_extra_request(self):
        config = load_config("config.example.json")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cache_path = root / "var" / "departures.json"
            fetched_at = datetime.now(HAMBURG_TZ) - timedelta(minutes=2)
            cached_departure = Departure(
                "21", "U Niendorf Nord", fetched_at + timedelta(minutes=6)
            )
            DepartureCache(cache_path).save(
                [cached_departure], fetched_at, departure_source(config)
            )
            arguments = Namespace(
                config="config.example.json",
                cache=str(root / "stations.json"),
                departure_cache=str(cache_path),
                once=True,
                output=str(root / "board.png"),
            )
            client = Mock()
            client.departure_list.side_effect = GeofoxError("offline")
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch(
                    "hvv_display.main.resolve_stations", return_value=config.stations
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=False),
                patch("hvv_display.main.signal.signal"),
                patch(
                    "hvv_display.main.update_board", return_value=("rendered",)
                ) as render,
            ):
                self.assertEqual(run(), 1)

            client.departure_list.assert_called_once()
            self.assertEqual(render.call_args.args[0], [cached_departure])
            self.assertTrue(render.call_args.kwargs["stale"])
            self.assertIsNone(render.call_args.kwargs["retry_seconds"])

    def test_cache_write_failure_does_not_discard_a_successful_refresh(self):
        config = load_config("config.example.json")
        now = datetime.now(HAMBURG_TZ)
        client = Mock()
        client.departure_list.return_value = [Departure("21", "Ziel", now)]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            arguments = Namespace(
                config="config.example.json",
                cache=str(root / "stations.json"),
                departure_cache=str(root / "var" / "departures.json"),
                once=True,
                output=str(root / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch(
                    "hvv_display.main.DepartureCache.save",
                    side_effect=OSError("disk full"),
                ),
                patch("hvv_display.main.update_board", return_value=("rendered",)),
                patch("hvv_display.main.signal.signal"),
            ):
                self.assertEqual(run(), 0)
        client.departure_list.assert_called_once()

    def test_unsynchronized_time_is_rendered_without_geofox_request(self) -> None:
        config = load_config("config.example.json")
        client = Mock()
        with TemporaryDirectory() as directory:
            output = Path(directory) / "board.png"
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=str(output),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=False,
                ),
                patch("hvv_display.main.signal.signal"),
            ):
                result = run()

        self.assertEqual(result, 1)
        client.departure_list.assert_not_called()
        self.assertEqual(config.night_shutdown.start.strftime("%H:%M"), "21:00")

    def test_night_shutdown_blanks_display_and_pauses_geofox(self) -> None:
        client = Mock()
        now = datetime(2026, 7, 27, 22, 0, tzinfo=HAMBURG_TZ)
        with TemporaryDirectory() as directory:
            config_raw = json.loads(
                Path("config.example.json").read_text(encoding="utf-8")
            )
            config_raw["night_shutdown"]["enabled"] = True
            config_path = Path(directory) / "config.json"
            config_path.write_text(json.dumps(config_raw), encoding="utf-8")
            output = Path(directory) / "board.png"
            arguments = Namespace(
                config=str(config_path),
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=str(output),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch("hvv_display.main.datetime") as mocked_datetime,
                patch("hvv_display.main.signal.signal"),
            ):
                mocked_datetime.now.return_value = now
                result = run()

            with Image.open(output) as image:
                self.assertEqual(image.getextrema(), ((0, 0), (0, 0), (0, 0)))
        self.assertEqual(result, 0)
        client.departure_list.assert_not_called()

    def test_startup_error_returns_configuration_exit_code(self) -> None:
        arguments = Namespace(
            config="missing.json",
            cache="stations.json",
            once=True,
            output="board.png",
        )
        with (
            patch("hvv_display.main._arguments", return_value=arguments),
            patch(
                "hvv_display.main.load_config",
                side_effect=ConfigError("invalid"),
            ),
            patch("hvv_display.main.HealthPublisher") as health,
        ):
            self.assertEqual(run(), 2)
        health.return_value.publish.assert_called_once_with(
            configuration_valid=False, service_running=False
        )

    def test_runtime_publishes_429_without_raw_error_or_credentials(self):
        config = load_config("config.example.json")
        with TemporaryDirectory() as directory:
            args = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=str(Path(directory) / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=args),
                patch("hvv_display.main.time.monotonic", return_value=100.0),
                patch("hvv_display.main.HealthPublisher") as health,
                patch("hvv_display.main.GeofoxClient") as client,
                patch(
                    "hvv_display.main.resolve_stations", return_value=config.stations
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=False),
                patch("hvv_display.main.signal.signal"),
            ):
                client.return_value.departure_list.side_effect = GeofoxError(
                    "secret-path-and-credentials",
                    http_status=429,
                    kind="rate_limit",
                    retry_after_seconds=120,
                )
                self.assertEqual(run(), 1)
            state = next(
                call.kwargs for call in health.return_value.publish.call_args_list
                if call.kwargs.get("error_kind") == "rate_limit"
            )
            self.assertEqual(state["error_kind"], "rate_limit")
            self.assertEqual(state["rate_limit_seconds"], 120)
            self.assertEqual(state["retry_seconds"], 120)
            self.assertEqual(state["consecutive_failures"], 1)
            self.assertFalse(state["network_connected"])
            self.assertNotIn("secret-path-and-credentials", str(state))

    def test_update_board_skips_unchanged_frame(self) -> None:
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        departure = Departure("21", "Ziel", now + timedelta(minutes=3))
        display = Mock()
        arguments = {
            "now": now,
            "last_updated": now,
            "stale": False,
            "error_message": None,
            "wifi_is_connected": True,
            "max_rows": 5,
            "output": None,
            "display": display,
        }
        state = update_board([departure], previous_state=None, **arguments)
        same_state = update_board(
            [departure],
            previous_state=state,
            **arguments,
        )
        self.assertEqual(same_state, state)
        display.show.assert_called_once()

    def test_display_transfer_failure_resets_state_for_reconnect(self) -> None:
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        departure = Departure("21", "Ziel", now + timedelta(minutes=3))
        display = Mock()
        display.show.side_effect = OSError("SPI-Verbindung getrennt")
        with self.assertRaises(OSError):
            update_board(
                [departure],
                now=now,
                last_updated=now,
                stale=False,
                error_message=None,
                wifi_is_connected=True,
                max_rows=5,
                previous_state=None,
                output=None,
                display=display,
            )
        display.show.assert_called_once()

    def test_update_board_writes_output_and_requires_a_destination(self) -> None:
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        with TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "board.png"
            state = update_board(
                [],
                now=now,
                last_updated=None,
                stale=False,
                error_message=None,
                wifi_is_connected=True,
                max_rows=5,
                previous_state=None,
                output=str(output),
                display=None,
            )
            self.assertTrue(output.is_file())
            with self.assertRaisesRegex(RuntimeError, "Kein Display"):
                update_board(
                    [],
                    now=now + timedelta(minutes=1),
                    last_updated=None,
                    stale=False,
                    error_message=None,
                    wifi_is_connected=True,
                    max_rows=5,
                    previous_state=state,
                    output=None,
                    display=None,
                )

    def test_continuous_mode_stops_cleanly_on_signal(self) -> None:
        config = load_config("config.example.json")
        handlers = []

        class StoppingClient:
            def departure_list(self, *_args, **_kwargs):
                handlers[0](15, None)
                return []

        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(Path(directory) / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=StoppingClient()),
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
            ):
                self.assertEqual(run(), 0)

    def test_continuous_mode_waits_and_does_not_poll_before_deadline(self) -> None:
        config = load_config("config.example.json")
        handlers = []
        client = Mock()
        client.departure_list.return_value = []

        def stop_during_sleep(_seconds):
            handlers[0](15, None)

        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(Path(directory) / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch(
                    "hvv_display.main.time.monotonic",
                    return_value=0,
                ),
                patch(
                    "hvv_display.main.time.sleep",
                    side_effect=stop_during_sleep,
                ) as sleep,
            ):
                self.assertEqual(run(), 0)
        client.departure_list.assert_called_once()
        sleep.assert_called_once_with(1.0)

    def test_continuous_mode_reuses_resolved_stations_after_deadline(self) -> None:
        config = load_config("config.example.json")
        handlers = []
        calls = 0

        def departures(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                handlers[0](15, None)
            return []

        client = Mock()
        client.departure_list.side_effect = departures
        resolved = Mock(return_value=config.stations)
        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json",
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(Path(directory) / "board.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch("hvv_display.main.resolve_stations", resolved),
                patch(
                    "hvv_display.main.clock_is_synchronized",
                    return_value=True,
                ),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch(
                    "hvv_display.main.time.monotonic",
                    side_effect=[0, 0, 0, 15, 15, 15, 15],
                ),
            ):
                self.assertEqual(run(), 0)

        self.assertEqual(client.departure_list.call_count, 2)
        resolved.assert_called_once()

    def test_continuous_mode_applies_changed_configuration_immediately(self) -> None:
        for initial_failure in (False, True):
            with self.subTest(initial_failure=initial_failure):
                self._check_continuous_configuration_changes(initial_failure)

    def _check_continuous_configuration_changes(self, initial_failure):
        handlers = []
        clients = []
        client_credentials = []
        departures_calls = 0
        configuration_changes = 0
        first_display = Mock()
        replacement_display = Mock()

        def create_client(*args, **_kwargs):
            client = Mock()
            client.departure_list.side_effect = departures
            clients.append(client)
            client_credentials.append(args[1:3])
            return client

        def departures(*_args, **_kwargs):
            nonlocal departures_calls
            departures_calls += 1
            if departures_calls == 4:
                handlers[0](15, None)
            return []

        with TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_raw = json.loads(
                Path("config.example.json").read_text(encoding="utf-8")
            )
            config_path.write_text(json.dumps(config_raw), encoding="utf-8")
            credentials_path = Path(directory) / "credentials.env"
            credentials_path.write_text(
                "GEOFOX_USER=old-user\nGEOFOX_PASSWORD=old-password\n",
                encoding="utf-8",
            )
            arguments = Namespace(
                config=str(config_path),
                credentials=str(credentials_path),
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=None,
            )

            def save_changed_configuration(_seconds):
                nonlocal configuration_changes
                configuration_changes += 1
                if configuration_changes == 1:
                    config_raw["display"]["rotate"] = 1
                    config_path.write_text(json.dumps(config_raw), encoding="utf-8")
                elif configuration_changes == 2:
                    credentials_path.write_text(
                        "GEOFOX_USER=new-user\nGEOFOX_PASSWORD=new-password\n",
                        encoding="utf-8",
                    )
                else:
                    config_raw["display"]["rotate"] = 2
                    config_path.write_text(json.dumps(config_raw), encoding="utf-8")

            monotonic_calls = 0

            def monotonic_after_first_call():
                nonlocal monotonic_calls
                monotonic_calls += 1
                if monotonic_calls == 1:
                    return 0
                if monotonic_calls == 2:
                    return 20
                return 40

            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", side_effect=create_client),
                patch(
                    "hvv_display.main.resolve_stations",
                    side_effect=lambda _client, stations, _cache: stations,
                ),
                patch(
                    "hvv_display.main.Ili9341Display",
                    side_effect=[
                        OSError("initially disconnected") if initial_failure
                        else first_display,
                        replacement_display, OSError("display disconnected"),
                    ],
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=True),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch(
                    "hvv_display.main.time.monotonic",
                    side_effect=monotonic_after_first_call,
                ),
                patch(
                    "hvv_display.main.time.sleep",
                    side_effect=save_changed_configuration,
                ),
            ):
                self.assertEqual(run(), 0)

        self.assertEqual(len(clients), 4)
        if not initial_failure:
            first_display.close.assert_called_once()
        replacement_display.close.assert_called_once()
        self.assertEqual(client_credentials[0], ("old-user", "old-password"))
        self.assertEqual(client_credentials[1], ("old-user", "old-password"))
        self.assertEqual(client_credentials[2], ("new-user", "new-password"))
        self.assertEqual(client_credentials[3], ("new-user", "new-password"))

    def test_display_transfer_failure_is_recovered_for_next_cycle(self) -> None:
        config = load_config("config.example.json")
        display = Mock()
        display.show.side_effect = OSError("SPI disconnected")
        client = Mock()
        client.departure_list.return_value = []
        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json",
                credentials=str(Path(directory) / "missing.env"),
                cache=str(Path(directory) / "stations.json"),
                once=True,
                output=None,
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient", return_value=client),
                patch("hvv_display.main.Ili9341Display", return_value=display),
                patch("hvv_display.main.HealthPublisher") as health,
                patch(
                    "hvv_display.main.resolve_stations",
                    return_value=config.stations,
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.signal.signal"),
            ):
                self.assertEqual(run(), 1)
        display.show.assert_called_once()
        details = health.return_value.publish.call_args.kwargs["display_diagnostics"]
        self.assertEqual(details["last_error_kind"], "transfer")
        self.assertEqual(details["error_count"], 1)

    def test_silent_display_loss_recovers_even_when_visible_frame_is_unchanged(self):
        for night in (False, True):
            with self.subTest(night_shutdown=night):
                self._check_periodic_display_recovery(night)

    def test_initialization_and_reset_faults_are_published_then_recover(self):
        for failure in ("initialization", "reset"):
            with self.subTest(failure=failure):
                self._check_periodic_display_recovery(False, failure)

    def test_slow_geofox_interval_does_not_delay_display_or_health_recovery(self):
        self._check_periodic_display_recovery(False, refresh_seconds=3600)

    def _check_periodic_display_recovery(self, night, failure=None, refresh_seconds=15):
        config = load_config("config.example.json")
        config = replace(
            config,
            night_shutdown=replace(config.night_shutdown, enabled=night),
            api=replace(config.api, refresh_seconds=refresh_seconds),
        )
        now = datetime(2026, 11, 14, 23 if night else 12, tzinfo=HAMBURG_TZ)
        elapsed = 0.0
        handlers = []
        published = []
        startup = []

        def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds

        def publish(**values):
            if values["display_available"] is None:
                startup.append(values)
                return
            published.append(values)
            if len(published) == 6:
                handlers[0](15, None)

        with (
            TemporaryDirectory() as directory,
            patch("luma.core.interface.serial.spi", return_value=Mock()),
            patch("luma.lcd.device.backlit_device.__rpi_gpio__", return_value=Mock()),
            patch("atexit.register"),
            patch("hvv_display.main.time.monotonic", side_effect=lambda: elapsed),
            patch("hvv_display.main.time.sleep", side_effect=sleep),
        ):
            display = Ili9341Display(config.display)
            injected = False
            real_recover = display.recover_if_due

            def create_display(_config):
                nonlocal injected
                self.assertEqual(len(startup), 1)
                if failure == "initialization" and not injected:
                    injected = True
                    raise OSError("secret GPIO path")
                return display

            def recover_display():
                nonlocal injected
                if failure == "reset" and elapsed >= 60 and not injected:
                    injected = True
                    raise OSError("secret GPIO path")
                return real_recover()
            arguments = Namespace(
                config="config.example.json",
                credentials=str(Path(directory) / "missing.env"),
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=None,
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.load_config", return_value=config),
                patch("hvv_display.main.Ili9341Display", side_effect=create_display),
                patch.object(display, "show", wraps=display.show) as show,
                patch.object(
                    display, "recover_if_due", side_effect=recover_display
                ) as recover,
                patch("hvv_display.main.datetime") as dates,
                patch("hvv_display.main.GeofoxClient") as client,
                patch(
                    "hvv_display.main.resolve_stations", return_value=config.stations
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=True),
                patch("hvv_display.main.HealthPublisher") as health,
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
            ):
                dates.now.return_value = now
                client.return_value.departure_list.return_value = []
                health.return_value.publish.side_effect = publish
                self.assertEqual(run(), 0)
            # Six cycles: draw initially and after the 60-second reset only.
            # This verifies recovery bypasses BOTH application caching and the
            # real luma framebuffer, even for an unchanged black night frame.
            self.assertEqual(
                recover.call_count, 5 if failure == "initialization" else 6
            )
            self.assertEqual(show.call_count, 2)
            self.assertEqual(len(startup), 1)
            self.assertEqual(startup[0]["display_diagnostics"]["error_count"], 0)
            self.assertEqual(
                show.call_args_list[0].args[0].tobytes(),
                show.call_args_list[1].args[0].tobytes(),
            )
            if night:
                self.assertEqual(set(show.call_args.args[0].tobytes()), {0})
                client.return_value.departure_list.assert_not_called()
            elif refresh_seconds > 15:
                client.return_value.departure_list.assert_called_once()
            self.assertTrue(all(value["refresh_seconds"] == 15 for value in published))
            if failure:
                failed = [
                    value for value in published if not value["display_available"]
                ]
                self.assertEqual(len(failed), 1)
                self.assertEqual(
                    failed[0]["display_diagnostics"]["last_error_kind"], failure
                )
                self.assertNotIn("secret GPIO path", str(published))
                details = published[-1]["display_diagnostics"]
                self.assertEqual(details["error_count"], 1)
                self.assertEqual(details["consecutive_failures"], 0)
                self.assertGreater(details["recovery_successes"], 0)
                self.assertTrue(published[-1]["display_available"])
            else:
                self.assertTrue(all(value["display_available"] for value in published))

    def test_output_failure_does_not_report_a_gpio_fault(self):
        with TemporaryDirectory() as directory:
            arguments = Namespace(
                config="config.example.json", cache=str(Path(directory) / "stations"),
                once=True, output=str(Path(directory) / "output.png"),
            )
            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient"),
                patch("hvv_display.main.resolve_stations", return_value=()),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=True),
                patch("hvv_display.main.signal.signal"),
                patch("hvv_display.main.HealthPublisher") as health,
                patch(
                    "hvv_display.main.update_board", side_effect=OSError("disk full")
                ),
            ):
                self.assertEqual(run(), 1)
        self.assertIsNone(health.return_value.publish.call_args.kwargs["display_diagnostics"])

    def test_invalid_changed_configuration_keeps_previous_values(self) -> None:
        handlers = []
        departures_calls = 0

        def departures(*_args, **_kwargs):
            nonlocal departures_calls
            departures_calls += 1
            if departures_calls == 2:
                handlers[0](15, None)
            return []

        with TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_path.write_text(
                Path("config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            output = Path(directory) / "board.png"
            arguments = Namespace(
                config=str(config_path),
                credentials=str(Path(directory) / "missing.env"),
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(output),
            )

            def save_invalid_configuration(_seconds):
                config_path.write_text("{invalid", encoding="utf-8")

            monotonic_calls = 0

            def monotonic_after_first_call():
                nonlocal monotonic_calls
                monotonic_calls += 1
                if monotonic_calls == 1:
                    return 0
                if monotonic_calls == 2:
                    return 20
                return 40

            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient") as client_class,
                patch(
                    "hvv_display.main.resolve_stations",
                    side_effect=lambda _client, stations, _cache: stations,
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch("hvv_display.main.wifi_connected", return_value=True),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch(
                    "hvv_display.main.time.monotonic",
                    side_effect=monotonic_after_first_call,
                ),
                patch(
                    "hvv_display.main.time.sleep",
                    side_effect=save_invalid_configuration,
                ),
            ):
                client_class.return_value.departure_list.side_effect = departures
                self.assertEqual(run(), 0)

        self.assertEqual(client_class.call_count, 1)

    def test_configuration_stat_error_keeps_previous_values(self) -> None:
        handlers = []
        config = load_config("config.example.json")
        with TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_path.write_text(
                Path("config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            arguments = Namespace(
                config=str(config_path),
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(Path(directory) / "board.png"),
            )
            original_stat = Path.stat
            stat_calls = 0

            def stat_with_one_failure(path, *args, **kwargs):
                nonlocal stat_calls
                if path == config_path:
                    stat_calls += 1
                    if stat_calls == 2:
                        raise OSError("temporarily unavailable")
                return original_stat(path, *args, **kwargs)

            def stop_after_departure(*_args, **_kwargs):
                handlers[0](15, None)
                return []

            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient") as client_class,
                patch(
                    "hvv_display.main.resolve_stations", return_value=config.stations
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch("hvv_display.main.Path.stat", new=stat_with_one_failure),
            ):
                client_class.return_value.departure_list.side_effect = (
                    stop_after_departure
                )
                self.assertEqual(run(), 0)

            self.assertEqual(stat_calls, 2)

    def test_sleep_stat_error_does_not_stop_the_refresh_loop(self) -> None:
        handlers = []
        config = load_config("config.example.json")
        with TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_path.write_text(
                Path("config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            arguments = Namespace(
                config=str(config_path),
                cache=str(Path(directory) / "stations.json"),
                once=False,
                output=str(Path(directory) / "board.png"),
            )
            original_stat = Path.stat
            stat_calls = 0

            def stat_with_one_failure(path, *args, **kwargs):
                nonlocal stat_calls
                if path == config_path:
                    stat_calls += 1
                    if stat_calls == 3:
                        raise OSError("temporarily unavailable")
                return original_stat(path, *args, **kwargs)

            def stop_during_sleep(_seconds):
                handlers[0](15, None)

            with (
                patch("hvv_display.main._arguments", return_value=arguments),
                patch("hvv_display.main.GeofoxClient") as client_class,
                patch(
                    "hvv_display.main.resolve_stations", return_value=config.stations
                ),
                patch("hvv_display.main.clock_is_synchronized", return_value=True),
                patch(
                    "hvv_display.main.signal.signal",
                    side_effect=lambda _signal, handler: handlers.append(handler),
                ),
                patch("hvv_display.main.Path.stat", new=stat_with_one_failure),
                patch("hvv_display.main.time.monotonic", return_value=0),
                patch("hvv_display.main.time.sleep", side_effect=stop_during_sleep),
            ):
                client_class.return_value.departure_list.return_value = []
                self.assertEqual(run(), 0)

            self.assertEqual(stat_calls, 3)

    def test_main_exits_with_run_result(self) -> None:
        with (
            patch("hvv_display.main.run", return_value=7),
            patch("hvv_display.main.sys.exit") as exit_process,
        ):
            main()
        exit_process.assert_called_once_with(7)


if __name__ == "__main__":
    unittest.main()
