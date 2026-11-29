# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import base64
import errno
import json
import os
import stat
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from hvv_display.config import load_config
from hvv_display.departure_cache import DepartureCache, departure_source
from hvv_display.geofox import HAMBURG_TZ, GeofoxError
from hvv_display.health import HealthPublisher
from hvv_display.models import Departure
from hvv_display.web import (
    WebApplication,
    _departure_payload,
    _departure_rows,
    _settings_field_errors,
    hardware_status,
    hash_web_password,
    load_credentials,
    make_handler,
    save_config,
    save_credentials,
    verify_web_password,
)


class WebApplicationTest(unittest.TestCase):
    def test_shared_initial_password_cannot_be_restored_through_settings(self):
        original = self.app.access_token
        with self.assertRaisesRegex(ValueError, "individuelles Webpasswort"):
            self.app.save_web_password("hvv-anzeiger")
        self.assertEqual(self.app.access_token, original)
        self.assertFalse(self.app.web_env_path.exists())

    def test_diagnostics_reads_service_status_without_geofox_or_configuration(self):
        publisher = HealthPublisher(self.app.health_file)
        publisher.publish(configuration_valid=True, network_connected=False)
        with patch.object(self.app, "_client", side_effect=AssertionError("No API")):
            page = self.app.diagnostics().decode()
        self.assertIn("Gesundheit &amp; Diagnose", page)
        self.assertIn("Veraltet / eingeschränkt", page)
        self.assertIn("Letzter erfolgreicher Geofox-Abruf", page)
        self.assertIn("Rate-Limit aktiv", page)
        self.assertIn('href="/api/health"', page)
        self.assertNotIn(str(self.app.health_file), page)

    def test_health_routes_require_authentication_and_return_distinct_http_codes(self):
        self.app.access_token = hash_web_password("test-web-password")
        publisher = HealthPublisher(self.app.health_file)
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}"
        auth = "Basic " + base64.b64encode(b"hvv-anzeiger:test-web-password").decode()
        try:
            api_paths = (
                "/api/health",
                "/api/diagnostics",
                "/api/info",
                "/diagnostics",
            )
            for path in api_paths:
                with self.assertRaises(HTTPError) as denied:
                    urlopen(base_url + path)  # noqa: S310
                self.assertEqual(denied.exception.code, 401)
            info_request = Request(  # noqa: S310
                base_url + "/api/info", headers={"Authorization": auth}
            )
            with urlopen(info_request) as response:  # noqa: S310
                self.assertEqual(
                    json.load(response)["meta"],
                    {
                        "app": "HVV-Anzeiger",
                        "version": "3.1.2",
                        "author": "Ben1991",
                        "license": (
                            "GPLv3 + Commons Clause (Free for personal use only)"
                        ),
                        "repository": "https://github.com/Ben1991/hvv-anzeiger",
                    },
                )
            with urlopen(base_url + "/_healthz") as healthcheck:  # noqa: S310
                self.assertEqual(healthcheck.status, 204)
                self.assertEqual(healthcheck.read(), b"")
            with patch(
                "hvv_display.web_transport.ipaddress.ip_address",
                side_effect=ValueError,
            ):
                with self.assertRaises(HTTPError) as private_healthcheck:
                    urlopen(base_url + "/_healthz")  # noqa: S310
                self.assertEqual(private_healthcheck.exception.code, 401)
            with patch(
                "hvv_display.web_transport.ipaddress.ip_address",
                return_value=Mock(is_loopback=False),
            ):
                with self.assertRaises(HTTPError) as remote_healthcheck:
                    urlopen(base_url + "/_healthz")  # noqa: S310
                self.assertEqual(remote_healthcheck.exception.code, 401)
            for changes, status, expected in (
                ({"network_connected": True}, 200, "healthy"),
                ({"network_connected": False}, 503, "degraded"),
                ({"configuration_valid": False}, 500, "unavailable"),
            ):
                publisher.publish(
                    **(
                        {
                            "configuration_valid": True,
                            "network_connected": True,
                            "clock_synchronized": True,
                            "display_available": True,
                            "last_successful_fetch": datetime.now(HAMBURG_TZ),
                        }
                        | changes
                    )
                )
                request = Request(  # noqa: S310
                    base_url + "/api/health", headers={"Authorization": auth}
                )
                try:
                    response = urlopen(request)  # noqa: S310
                except HTTPError as error:
                    response = error
                with response:
                    self.assertEqual(response.code, status)
                    self.assertEqual(response.headers["Cache-Control"], "no-store")
                    data = response.read()
                    self.assertLess(len(data), 8192)
                    self.assertEqual(json.loads(data)["status"], expected)
            request = Request(  # noqa: S310
                base_url + "/diagnostics", headers={"Authorization": auth}
            )
            with urlopen(request) as response:  # noqa: S310
                self.assertIn(b"Support-Diagnose", response.read())
            with patch.object(self.app, "allow_health_request", return_value=False):
                with self.assertRaises(HTTPError) as limited:
                    urlopen(request)  # noqa: S310
                self.assertEqual(limited.exception.code, 429)
                self.assertEqual(limited.exception.headers["Retry-After"], "1")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_health_rate_limit_is_bounded_and_recovers(self):
        with patch("hvv_display.web.time.monotonic", return_value=100):
            self.assertTrue(all(self.app.allow_health_request() for _ in range(20)))
            self.assertFalse(self.app.allow_health_request())
        with patch("hvv_display.web.time.monotonic", return_value=101):
            self.assertTrue(self.app.allow_health_request())
        self.assertEqual(len(self.app._health_requests), 20)

    def test_diagnostics_api_reports_display_fault_with_http_200_without_geofox(self):
        from hvv_display.health import DisplayDiagnostics

        details = DisplayDiagnostics()
        details.failed("reset", datetime.now(UTC))
        HealthPublisher(self.app.health_file).publish(
            configuration_valid=True, display_available=False,
            display_diagnostics=details.snapshot(),
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/api/diagnostics"
            with patch.object(
                self.app, "_client", side_effect=AssertionError("No API")
            ), patch("hvv_display.web.LOG.info") as access_log:
                with urlopen(url) as response:  # noqa: S310
                    self.assertEqual(response.status, 200)
                    data = json.load(response)
            access_log.assert_not_called()
            self.assertEqual(data["status"], "unavailable")
            self.assertFalse(data["display_available"])
            self.assertEqual(data["display_diagnostics"]["last_error_kind"], "reset")
            self.assertEqual(data["display_diagnostics"]["error_count"], 1)
            page = self.app.diagnostics().decode()
            self.assertIn("Erkannte Displayfehler seit Dienststart", page)
            self.assertIn("Reset fehlgeschlagen", page)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_diagnostics_formats_timestamps_and_durations_for_readability(self):
        now = datetime.now(HAMBURG_TZ)
        publisher = HealthPublisher(self.app.health_file)
        publisher.started_at = now - timedelta(days=2, hours=3)
        publisher.publish(
            configuration_valid=True, last_successful_fetch=now,
            retry_seconds=75, rate_limit_seconds=3600,
        )
        page = self.app.diagnostics().decode()
        self.assertIn("2 Tage 3 Std.", page)
        self.assertIn("1 Min. 15 Sek.", page)
        self.assertIn("1 Std. 0 Min.", page)
        self.assertIn(now.astimezone(UTC).strftime("%d.%m.%Y"), page)

    def test_due_departure_shows_sofort_for_every_countdown_unit(self) -> None:
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        departure = Departure("21", "Ziel", now)
        for unit in ("min", "m", "none"):
            with self.subTest(unit=unit):
                payload = _departure_payload([departure], now, minute_unit=unit)
                self.assertEqual(payload[0]["display_time"], "sofort")
                self.assertEqual(payload[0]["minutes"], 0)
                rows = _departure_rows(payload)
                self.assertIn(">sofort</time>", rows)
                self.assertNotIn("in 0 min", rows)

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.config = root / "config.json"
        self.config.write_text(
            (Path(__file__).parents[1] / "config.example.json").read_text(
                encoding="utf-8"
            ),
            encoding="utf-8",
        )
        self.credentials = root / "var" / "credentials.env"
        self.app = WebApplication(self.config, self.credentials, root / "stations.json")

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_credentials_are_saved_securely_and_password_is_not_rendered(self) -> None:
        save_credentials(self.credentials, "application-id", "secret-value")
        self.assertEqual(
            load_credentials(self.credentials)["GEOFOX_USER"], "application-id"
        )
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(self.credentials.stat().st_mode), 0o600)
        settings = self.app.settings().decode("utf-8")
        self.assertIn("application-id", settings)
        self.assertNotIn("secret-value", settings)

    def test_credentials_reject_environment_file_record_injection(self) -> None:
        with self.assertRaisesRegex(ValueError, "keine Zeilenumbrüche"):
            save_credentials(self.credentials, "application-id", "secret\nHTTPS_PROXY=http://attacker")

    def test_web_password_verification_rejects_unknown_algorithm(self) -> None:
        self.assertFalse(verify_web_password("secret", "bcrypt$1$salt$digest"))

    def test_config_save_preserves_active_file_if_atomic_write_is_blocked(self) -> None:
        original = self.config.read_bytes()
        raw_config = json.loads(original)
        raw_config["display"]["rotate"] = 2
        with patch(
            "hvv_display.config_backup.tempfile.mkstemp",
            side_effect=OSError(errno.EROFS, "Read-only file system"),
        ):
            with self.assertRaises(OSError):
                save_config(self.config, raw_config)
        self.assertEqual(self.config.read_bytes(), original)

    def test_settings_and_dashboard_include_csrf_tokens(self) -> None:
        settings = self.app.settings().decode("utf-8")
        dashboard = self.app.dashboard().decode("utf-8")
        self.assertIn(f'name="csrf_token" value="{self.app.csrf_token}"', settings)
        self.assertIn(f'name="csrf_token" value="{self.app.csrf_token}"', dashboard)
        self.assertIn('name="web_password"', settings)
        self.assertIn("HVV-Anzeiger 3.1.2 by Ben1991", dashboard)
        self.assertIn(
            'target="_blank" rel="noopener noreferrer">GitHub</a>',
            dashboard,
        )

    def test_web_password_is_saved_with_restricted_permissions_and_used_immediately(
        self,
    ) -> None:
        web_env = Path(self.directory.name) / "var" / "web.env"
        application = WebApplication(
            self.config,
            self.credentials,
            Path(self.directory.name),
            access_token=hash_web_password("hvv-anzeiger"),
            web_env_path=web_env,
        )
        application.save_web_password("new-password")
        self.assertTrue(verify_web_password("new-password", application.access_token))
        self.assertIn("HVV_WEB_PASSWORD_HASH=", web_env.read_text())
        self.assertTrue(verify_web_password("new-password", application.access_token))
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(web_env.stat().st_mode), 0o600)

    def test_remote_access_requires_a_bearer_token(self) -> None:
        with self.assertRaisesRegex(ValueError, "HVV_WEB_PASSWORD_HASH"):
            from hvv_display.web import run

            run(  # noqa: S104
                host="0.0.0.0",  # noqa: S104
                config=str(self.config),
                credentials=str(self.credentials),
            )

    def test_remote_access_requires_tls(self) -> None:
        from hvv_display.web import run

        with self.assertRaisesRegex(ValueError, "TLS"):
            run(
                host="0.0.0.0",  # noqa: S104
                config=str(self.config),
                credentials=str(self.credentials),
                access_token=hash_web_password("test-web-password"),
            )

    def test_remote_access_accepts_browser_basic_auth_with_web_token(self) -> None:
        from hvv_display.web import WebApplication

        test_password = "test-web-password"  # noqa: S105
        application = WebApplication(
            self.config,
            self.credentials,
            Path(self.directory.name),
            access_token=hash_web_password(test_password),
        )
        header = "Basic " + base64.b64encode(
            f"hvv-anzeiger:{test_password}".encode()
        ).decode()
        self.assertTrue(application.authorize({"Authorization": header}))
        self.assertFalse(
            application.authorize({"Authorization": "Basic aHZ2LWFuemVpZ2VyOndyb25n"})
        )

    def test_settings_contains_every_config_section_and_explanations(self) -> None:
        settings = self.app.settings().decode("utf-8")
        for section in ("api", "display", "night_shutdown", "stations"):
            self.assertIn(section, settings)
        self.assertIn("Bedienbare Felder", settings)
        self.assertIn("Sekunden zwischen Abfragen", settings)

    def test_settings_renders_errors_next_to_the_affected_field_and_station(
        self,
    ) -> None:
        field_errors = _settings_field_errors(
            "Haltestelle 1: Filter für Linie U2 ist ungültig"
        )
        settings = self.app.settings(
            "Nicht gespeichert",
            field_errors={
                **field_errors,
                "display.time_mode": "Ungültiger Wert",
            },
        ).decode("utf-8")

        self.assertIn(
            'data-field-error="display.time_mode">Ungültiger Wert</span>', settings
        )
        self.assertIn(
            'data-field-error="stations[0].routes">'
            "Haltestelle 1: Filter für Linie U2 ist ungültig</p>",
            settings,
        )

    def test_settings_exposes_one_global_time_display_configuration(self) -> None:
        settings = self.app.settings().decode("utf-8")
        self.assertIn('id="display.time_mode"', settings)
        self.assertIn('value="departure_time"', settings)
        self.assertIn('id="display.minute_unit"', settings)
        self.assertIn("syncTimeDisplayControls", settings)

    def test_settings_exposes_an_accessible_station_label_checkbox(self) -> None:
        settings = self.app.settings().decode("utf-8")
        self.assertIn('id="display.show_station_label"', settings)
        self.assertIn('type="checkbox"', settings)
        self.assertIn("Haltestellen-Label anzeigen", settings)
        self.assertIn("Bei mehreren Haltestellen", settings)
        self.assertIn("control.type==='checkbox'?control.checked", settings)

    def test_station_search_is_below_name_and_selection_completes_station_setup(
        self,
    ) -> None:
        settings = self.app.settings().decode("utf-8")
        name_position = settings.index('data-station-field="name"')
        search_position = settings.index("data-station-search")
        city_position = settings.index('data-station-field="city"')

        self.assertLess(name_position, search_position)
        self.assertLess(search_position, city_position)
        self.assertNotIn('<option value="">Treffer auswählen', settings)
        self.assertIn("defaultStationLabel", settings)
        self.assertIn("So richtest du eine Haltestelle ein", settings)
        self.assertIn('data-line-search', settings)
        self.assertIn("updateLinePicker", settings)
        self.assertIn(
            "card.querySelector('[data-load-lines]').disabled=false", settings
        )
        self.assertIn(
            "select.addEventListener('change',()=>applyStation(select))", settings
        )
        self.assertNotIn(
            "loadLines(card.querySelector('[data-load-lines]'))", settings
        )

    def test_departure_payload_uses_the_shared_time_formatter(self) -> None:
        now = datetime(2026, 7, 27, 18, 35, tzinfo=HAMBURG_TZ)
        departure = Departure("21", "Ziel", now + timedelta(minutes=7, seconds=30))
        countdown = _departure_payload([departure], now, minute_unit="m")[0]
        clock = _departure_payload(
            [departure], now, time_mode="departure_time", minute_unit="none"
        )[0]
        self.assertEqual(countdown["display_time"], "8 m")
        self.assertEqual(countdown["minutes"], 8)
        self.assertEqual(clock["display_time"], "18:42")
        self.assertEqual(clock["time_mode"], "departure_time")

        hidden = _departure_payload(
            [departure], now, show_station_label=False
        )[0]
        self.assertEqual(hidden["station"], "")
        self.assertEqual(hidden["line"], departure.line)
        self.assertEqual(hidden["destination"], departure.destination)

    def test_dashboard_contains_departures_hardware_status_and_restart_action(
        self,
    ) -> None:
        now = datetime.now(HAMBURG_TZ).replace(second=0, microsecond=0)
        departure = Departure(
            "21", "U Niendorf Nord", now + timedelta(minutes=4), station_label="R"
        )
        with patch.object(self.app, "departures", return_value=([{
            "line": departure.line,
            "destination": departure.destination,
            "station": departure.station_label,
            "time": departure.departure_time.strftime("%H:%M"),
            "minutes": 4,
            "delay_seconds": 0,
            "cancelled": False,
        }], None)), patch("hvv_display.web.hardware_status", return_value={
            "cpu": "12% Auslastung", "ram": "40% belegt", "storage": "80% frei"
        }):
            dashboard = self.app.dashboard().decode("utf-8")
        self.assertIn("U Niendorf Nord", dashboard)
        self.assertIn("12% Auslastung", dashboard)
        self.assertIn("System neu starten", dashboard)
        self.assertIn("/system/restart", dashboard)

    def test_web_restart_uses_cache_and_429_retry_without_an_extra_geofox_call(self):
        config = load_config(self.config)
        fetched_at = datetime.now(HAMBURG_TZ) - timedelta(minutes=2)
        departure = Departure(
            "21", "U Niendorf Nord", fetched_at + timedelta(minutes=6)
        )
        DepartureCache(self.app.departure_cache.path).save(
            [departure], fetched_at, departure_source(config)
        )
        restarted = WebApplication(
            self.config, self.credentials, Path(self.directory.name) / "stations.json"
        )
        client = type("Client", (), {})()
        client.departure_list = Mock(
            side_effect=GeofoxError(
                "rate limited",
                http_status=429,
                kind="rate_limit",
                retry_after_seconds=120,
            )
        )
        with (
            patch.object(restarted, "_client", return_value=client),
            patch("hvv_display.web.resolve_stations", return_value=config.stations),
        ):
            view = restarted.departure_view()
            page = restarted.dashboard().decode("utf-8")

        client.departure_list.assert_called_once()
        self.assertEqual(view["departures"][0]["line"], "21")
        self.assertTrue(view["stale"])
        self.assertIn("Daten veraltet", view["state"])
        self.assertEqual(view["retry_in_seconds"], 120)
        self.assertIn("Datenalter:", page)
        self.assertIn("Nächster Versuch in 120 Sekunden", page)

    def test_web_waits_for_clock_before_loading_cache_or_fetching_departures(self):
        config = load_config(self.config)
        fetched_at = datetime.now(HAMBURG_TZ) - timedelta(minutes=1)
        departure = Departure(
            "21", "U Niendorf Nord", fetched_at + timedelta(minutes=8)
        )
        self.app.departure_cache.save(
            [departure], fetched_at, departure_source(config)
        )
        client = type("Client", (), {})()
        client.departure_list = Mock(
            side_effect=GeofoxError("network unavailable")
        )
        load_cache = Mock(wraps=self.app.departure_cache.load)
        with (
            patch("hvv_display.web.time_is_synchronized", side_effect=[False, True]),
            patch.object(self.app.departure_cache, "load", load_cache),
            patch.object(self.app, "_client", return_value=client),
            patch("hvv_display.web.resolve_stations", return_value=config.stations),
        ):
            departures, error = self.app.departures()

            self.assertEqual(departures, [])
            self.assertEqual(error, "Systemzeit ist noch nicht synchronisiert.")
            self.assertIsNone(self.app._departure_source)
            load_cache.assert_not_called()

            view = self.app.departure_view()

        load_cache.assert_called_once()
        client.departure_list.assert_called_once()
        self.assertEqual(view["departures"][0]["line"], "21")
        self.assertTrue(view["stale"])

    def test_expired_web_cache_is_empty_and_shows_next_retry(self):
        config = load_config(self.config)
        fetched_at = datetime.now(HAMBURG_TZ) - timedelta(minutes=6)
        departure = Departure(
            "21", "U Niendorf Nord", fetched_at + timedelta(minutes=10)
        )
        self.app.departure_cache.save(
            [departure], fetched_at, departure_source(config)
        )
        client = type("Client", (), {})()
        client.departure_list = Mock(
            side_effect=GeofoxError(
                "rate limited", http_status=429, retry_after_seconds=120
            )
        )
        with (
            patch.object(self.app, "_client", return_value=client),
            patch("hvv_display.web.resolve_stations", return_value=config.stations),
        ):
            view = self.app.departure_view()

        self.assertEqual(view["departures"], [])
        self.assertTrue(view["expired"])
        self.assertIn("Daten veraltet", view["state"])
        self.assertIn("Nächster Versuch in 120 Sekunden", view["state"])

    def test_cache_write_failure_keeps_fresh_web_departures(self):
        config = load_config(self.config)
        client = type("Client", (), {})()
        client.departure_list = Mock(return_value=[
            Departure("21", "U Niendorf Nord", datetime.now(HAMBURG_TZ))
        ])
        with (
            patch.object(self.app, "_client", return_value=client),
            patch("hvv_display.web.resolve_stations", return_value=config.stations),
            patch.object(
                self.app.departure_cache, "save", side_effect=OSError("disk full")
            ),
        ):
            view = self.app.departure_view()

        self.assertEqual(view["departures"][0]["line"], "21")
        self.assertFalse(view["stale"])
        client.departure_list.assert_called_once()

    def test_dashboard_uses_shared_safe_line_style_and_escapes_line_text(self) -> None:
        with patch.object(
            self.app,
            "departures",
            return_value=(
                [
                    {
                        "line": "<script>alert(1)</script>",
                        "product": "unknown",
                        "station": "",
                        "destination": "Ziel",
                        "time": "12:04",
                        "minutes": 4,
                        "delay_seconds": 0,
                        "cancelled": False,
                    }
                ],
                None,
            ),
        ), patch(
            "hvv_display.web.hardware_status",
            return_value={"cpu": "", "ram": "", "storage": ""},
        ):
            dashboard = self.app.dashboard().decode("utf-8")
        self.assertIn("line-badge-neutral", dashboard)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", dashboard)
        self.assertNotIn("<script>alert(1)</script>", dashboard)

    def test_display_mode_is_reload_safe_responsive_and_read_only(self) -> None:
        with patch.object(
            self.app,
            "departures",
            return_value=(
                [
                    {
                        "line": "<script>alert(1)</script>",
                        "product": "bus",
                        "station": "R",
                        "destination": "Ziel <b>West</b>",
                        "time": "12:04",
                        "display_time": "4 m",
                        "time_mode": "countdown",
                        "minutes": 4,
                        "delay_seconds": 0,
                        "cancelled": False,
                    }
                ],
                None,
            ),
        ):
            display = self.app.display().decode("utf-8")
        self.assertIn('<body class="display-page">', display)
        self.assertIn('data-display-mode', display)
        self.assertNotIn('<meta http-equiv="refresh"', display)
        self.assertIn("/api/display", display)
        self.assertIn("line-badge-bus", display)
        self.assertIn(">12:04", display)
        self.assertNotIn("4 m", display)
        self.assertNotIn("in 4 min", display)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", display)
        self.assertIn("Ziel &lt;b&gt;West&lt;/b&gt;", display)
        self.assertNotIn("<script>alert(1)</script>", display)
        self.assertNotIn("/settings", display)
        self.assertNotIn("/system/restart", display)
        self.assertNotIn("csrf_token", display)

    def test_display_mode_distinguishes_error_and_empty_states(self) -> None:
        with patch.object(
            self.app, "departures", return_value=([], "Geofox ist nicht erreichbar")
        ):
            error_display = self.app.display().decode("utf-8")
        self.assertIn(
            'id="display-state">Daten veraltet. Geofox ist nicht erreichbar',
            error_display,
        )
        self.assertIn('class="empty"', error_display)

        with patch.object(self.app, "departures", return_value=([], None)):
            empty_display = self.app.display().decode("utf-8")
        self.assertIn('id="display-state">Daten aktuell.', empty_display)
        self.assertIn('class="empty"', empty_display)

    def test_display_route_requires_authentication_and_sets_security_headers(
        self,
    ) -> None:
        application = WebApplication(
            self.config,
            self.credentials,
            Path(self.directory.name),
            access_token=hash_web_password("test-web-password"),
        )
        with patch.object(application, "display", return_value=b"display"):
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(application))
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base_url = f"http://127.0.0.1:{server.server_port}"
            try:
                with self.assertRaises(HTTPError) as denied:
                    urlopen(f"{base_url}/display")  # noqa: S310
                self.assertEqual(denied.exception.code, 401)

                auth = "Basic " + base64.b64encode(
                    b"hvv-anzeiger:test-web-password"
                ).decode()
                request = Request(  # noqa: S310
                    f"{base_url}/display", headers={"Authorization": auth}
                )
                with urlopen(request) as response:  # noqa: S310
                    self.assertEqual(response.read(), b"display")
                    self.assertEqual(
                        response.headers["Content-Security-Policy"],
                        "default-src 'none'; style-src 'unsafe-inline'; "
                        "script-src 'unsafe-inline'; img-src 'self' data:; "
                        "connect-src 'self'; base-uri 'none'; form-action 'self'; "
                        "frame-ancestors 'none'",
                    )
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_restart_uses_non_interactive_sudo(self) -> None:
        result = type("Result", (), {"returncode": 0})()
        with patch("hvv_display.web.subprocess.run", return_value=result) as run:
            WebApplication.restart_system()
        run.assert_called_once_with(
            ["/usr/bin/sudo", "-n", "systemctl", "reboot"],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_hardware_status_has_expected_keys(self) -> None:
        self.assertEqual(set(hardware_status()), {"cpu", "ram", "storage"})

    def test_station_suggestions_use_geofox_candidates_without_exposing_credentials(
        self,
    ) -> None:
        candidates = [{
            "name": "Markt",
            "city": "Hamburg",
            "id": "Master:1",
            "combinedName": "Hamburg, Markt",
        }]
        with patch("hvv_display.web.GeofoxClient") as client_class:
            client_class.return_value.find_stations.return_value = candidates
            self.assertEqual(
                self.app.station_suggestions("Markt", "Hamburg"), candidates
            )
            client_class.return_value.find_stations.assert_called_once_with(
                "Markt", "Hamburg"
            )
        with self.assertRaisesRegex(ValueError, "mindestens zwei"):
            self.app.station_suggestions("M", "Hamburg")


if __name__ == "__main__":
    unittest.main()
