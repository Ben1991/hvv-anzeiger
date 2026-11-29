# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import io
import os
import tempfile
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from hvv_display.geofox import (
    HAMBURG_TZ,
    MAX_LINE_RESPONSE_BYTES,
    MAX_RESPONSE_BYTES,
    MAX_RETRY_AFTER_SECONDS,
    GeofoxClient,
    GeofoxError,
    _retry_after_seconds,
)
from hvv_display.models import Route, Station


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.body if size < 0 else self.body[:size]


class GeofoxErrorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.environment = patch.dict(
            os.environ,
            {
                "HVV_GEOFOX_RATE_LIMIT_FILE": str(
                    Path(self.temporary.name) / "gate.json"
                )
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def client_for(self, response: bytes) -> GeofoxClient:
        return GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: FakeResponse(response),
        )

    def test_credentials_are_required(self) -> None:
        with self.assertRaisesRegex(GeofoxError, "GEOFOX_USER"):
            GeofoxClient("https://example.test", "", "")

    def test_base_url_requires_safe_https_url(self) -> None:
        for base_url in (
            "http://example.test",
            "file:///etc/passwd",
            "https://user:secret@example.test",
            "https://example.test:444",
            "https://example.test/path?query=true",
            "https://example.test/path#fragment",
            "https://example.test:invalid",
        ):
            with self.subTest(base_url=base_url):
                with self.assertRaisesRegex(GeofoxError, "HTTPS|ungültig"):
                    GeofoxClient(base_url, "user", "secret")

    def test_http_401_has_safe_message(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/departureList",
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"errorDevInfo":"secret backend details"}'),
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )

        with self.assertRaisesRegex(
            GeofoxError, "Zugangsdaten oder Berechtigungen wurden abgelehnt"
        ):
            client._post("departureList", {})

    def test_http_rate_limit_and_server_errors_have_safe_messages(self) -> None:
        cases = ((429, "Anfragelimit"), (503, "Geofox ist aktuell nicht erreichbar"))
        for code, message in cases:
            with self.subTest(code=code):
                error = urllib.error.HTTPError(
                    "https://example.test/departureList",
                    code,
                    "Error",
                    {},
                    io.BytesIO(b"backend details"),
                )
                client = GeofoxClient(
                    "https://example.test",
                    "user",
                    "secret",
                    min_request_interval=0,
                    urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
                )
                with self.assertRaisesRegex(GeofoxError, message):
                    client._post("departureList", {})

    def test_unexpected_http_status_has_a_safe_message(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/departureList",
            400,
            "Bad Request",
            {},
            io.BytesIO(b"backend details"),
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )
        with self.assertRaisesRegex(GeofoxError, "HTTP 400"):
            client._post("departureList", {})

    def test_rate_limit_exposes_bounded_retry_after(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/departureList",
            429,
            "Too Many Requests",
            {"Retry-After": "9000"},
            io.BytesIO(b""),
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )

        with self.assertRaises(GeofoxError) as raised:
            client._post("departureList", {})
        self.assertEqual(
            raised.exception.retry_after_seconds,
            MAX_RETRY_AFTER_SECONDS,
        )

    def test_retry_after_supports_seconds_dates_and_invalid_values(self) -> None:
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        self.assertEqual(_retry_after_seconds("45", now=now), 45)
        self.assertEqual(
            _retry_after_seconds(
                "Mon, 27 Jul 2026 10:02:00 GMT",
                now=now,
            ),
            120,
        )
        self.assertEqual(
            _retry_after_seconds(
                "Mon, 27 Jul 2026 10:02:00",
                now=now,
            ),
            120,
        )
        for value in (None, "", "invalid", "0", "-2"):
            with self.subTest(value=value):
                self.assertIsNone(_retry_after_seconds(value, now=now))

    def test_network_errors_have_safe_message(self) -> None:
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                urllib.error.URLError("offline")
            ),
        )
        with self.assertRaisesRegex(GeofoxError, "nicht erreichbar"):
            client._post("departureList", {})

    def test_rate_limit_waits_only_for_remaining_interval(self) -> None:
        from hvv_display.geofox_rate_limit import GeofoxRequestGate

        gate_path = Path(self.temporary.name) / "pacing.json"
        gate_path.write_text('{"last_request_at":10,"retry_until":0}')
        gate = GeofoxRequestGate(gate_path)
        with (
            patch(
                "hvv_display.geofox_rate_limit.time.time",
                side_effect=[10.25, 11.25, 11.25],
            ),
            patch("hvv_display.geofox_rate_limit.time.sleep") as sleep,
        ):
            with gate.request(1.0):
                pass
        sleep.assert_called_once_with(0.75)

    def test_persisted_retry_after_defers_without_blocking(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test", 429, "Too Many", {"Retry-After": "600"}, None
        )
        first = self.client_for(b"")
        first._urlopen = lambda *_args, **_kwargs: (_ for _ in ()).throw(error)
        with self.assertRaises(GeofoxError):
            first.find_stations("Test", "Hamburg")

        second = self.client_for(b"")
        second._urlopen = lambda *_args, **_kwargs: self.fail(
            "shared backoff must prevent another API request"
        )
        with (
            patch("hvv_display.geofox_rate_limit.time.sleep") as sleep,
            self.assertRaises(GeofoxError) as raised,
        ):
            second.find_stations("Test", "Hamburg")
        sleep.assert_not_called()
        self.assertEqual(raised.exception.kind, "rate_limit")
        self.assertEqual(raised.exception.http_status, 429)
        self.assertGreater(raised.exception.retry_after_seconds, 0)

    def test_request_gate_write_failure_is_a_recoverable_geofox_error(self) -> None:
        client = self.client_for(b'{"returnCode":"OK","results":[]}')
        with (
            patch(
                "hvv_display.geofox_rate_limit.os.write",
                side_effect=OSError("disk full"),
            ),
            self.assertRaises(GeofoxError) as raised,
        ):
            client.find_stations("Test", "Hamburg")
        self.assertEqual(raised.exception.kind, "temporary")

    @unittest.skipIf(os.name == "nt", "Linux services use flock")
    def test_request_gate_lock_failure_closes_descriptor(self) -> None:
        import fcntl

        client = self.client_for(b'{"returnCode":"OK","results":[]}')
        with (
            patch.object(fcntl, "flock", side_effect=OSError("lock failed")),
            patch(
                "hvv_display.geofox_rate_limit.os.close",
                wraps=os.close,
            ) as close,
            self.assertRaises(GeofoxError) as raised,
        ):
            client.find_stations("Test", "Hamburg")
        close.assert_called_once()
        self.assertEqual(raised.exception.kind, "temporary")

    def test_api_error_uses_user_message(self) -> None:
        client = self.client_for(
            b'{"returnCode":"ERROR_TEXT","errorText":"Haltestelle ung\\u00fcltig",'
            b'"errorDevInfo":"internal"}'
        )
        with self.assertRaisesRegex(GeofoxError, "Haltestelle ungültig"):
            client._post("departureList", {})

    def test_api_error_sanitizes_external_text(self) -> None:
        client = self.client_for(
            b'{"returnCode":"ERROR\\nFORGED","errorText":"Fehler\\nFORGED\\u0000"}'
        )
        with (
            self.assertLogs("hvv_display.geofox", level="ERROR") as logs,
            self.assertRaises(GeofoxError) as raised,
        ):
            client._post("departureList", {})
        self.assertNotIn("\nFORGED", str(raised.exception))
        self.assertNotIn("\nFORGED", "\n".join(logs.output))

    def test_invalid_json_is_rejected(self) -> None:
        client = self.client_for(b"<html>not json</html>")
        with self.assertRaisesRegex(GeofoxError, "ungültige Antwort"):
            client._post("departureList", {})

    def test_non_object_json_is_rejected(self) -> None:
        client = self.client_for(b"[]")
        with self.assertRaisesRegex(GeofoxError, "kein Antwortobjekt"):
            client._post("departureList", {})

    def test_oversized_response_is_rejected_before_json_parsing(self) -> None:
        client = self.client_for(b"x" * (MAX_RESPONSE_BYTES + 1))
        with self.assertRaisesRegex(GeofoxError, "zu große Antwort"):
            client._post("departureList", {})

    def test_line_catalog_allows_a_bounded_large_response(self) -> None:
        response = (
            b'{"returnCode":"OK","lines":[],"padding":"'
            + b"x" * MAX_RESPONSE_BYTES
            + b'"}'
        )
        client = self.client_for(response)
        self.assertEqual(client.list_lines(), [])

    def test_line_catalog_still_rejects_an_unbounded_response(self) -> None:
        client = self.client_for(b"x" * (MAX_LINE_RESPONSE_BYTES + 1))
        with self.assertRaisesRegex(GeofoxError, "zu große Antwort"):
            client.list_lines()

    def test_invalid_departure_collection_is_rejected(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","departures":{"unexpected":"object"}}'
        )
        station = Station(
            "Test",
            "Hamburg",
            (Route("1", "Ziel"),),
            "Master:1",
            "T",
        )
        with self.assertRaisesRegex(GeofoxError, "Abfahrtsliste"):
            client.departure_list((station,))

    def test_station_search_rejects_ambiguous_exact_matches(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","results":['
            b'{"type":"STATION","id":"Master:1","name":"Markt",'
            b'"city":"Hamburg","combinedName":"Hamburg, Markt"},'
            b'{"type":"STATION","id":"Master:2","name":"Markt",'
            b'"city":"Hamburg","combinedName":"Hamburg, Markt (Nord)"}]}'
        )
        with self.assertRaisesRegex(GeofoxError, "nicht eindeutig"):
            client.find_station("Markt", "Hamburg")

    def test_station_search_returns_unique_exact_match(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","results":['
            b'{"type":"STATION","id":"Master:82015","name":"Recknitzstra\\u00dfe",'
            b'"city":"Hamburg","combinedName":"Recknitzstra\\u00dfe"}]}'
        )
        result = client.find_station("Recknitzstraße", "Hamburg")
        self.assertEqual(result["id"], "Master:82015")

    def test_station_search_returns_candidates_for_web_autocomplete(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","results":['
            b'{"type":"STATION","id":"Master:1","name":"Markt",'
            b'"city":"Hamburg","combinedName":"Hamburg, Markt"},'
            b'{"type":"STATION","id":"Master:2","name":"Markt",'
            b'"city":"Hamburg","combinedName":"Hamburg, Markt (Nord)"}]}'
        )
        results = client.find_stations("Markt", "Hamburg")
        self.assertEqual([result["id"] for result in results], ["Master:1", "Master:2"])

    def test_station_search_rejects_missing_station(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","results":['
            b'{"type":"ADDRESS","id":"Address:1","name":"Markt"}]}'
        )
        with self.assertRaisesRegex(GeofoxError, "nicht gefunden"):
            client.find_station("Markt", "Hamburg")

    def test_station_search_rejects_invalid_result_collection(self) -> None:
        client = self.client_for(b'{"returnCode":"OK","results":"invalid"}')
        with self.assertRaisesRegex(GeofoxError, "gültige Haltestellenliste"):
            client.find_stations("Markt", "Hamburg")

    def test_station_search_uses_combined_name_and_fallback_values(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","results":['
            b'{"type":"STATION","id":"Master:1",'
            b'"combinedName":"Hamburg, Markt Nord"}]}'
        )
        self.assertEqual(
            client.find_station("Markt", "Hamburg"),
            {
                "name": "Markt",
                "city": "Hamburg",
                "id": "Master:1",
                "type": "STATION",
                "serviceTypes": [],
            },
        )

    def test_malformed_departures_are_ignored(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","departures":['
            b'"invalid",'
            b'{"line":"invalid","timeOffset":1},'
            b'{"line":{"name":"1","direction":"Other"},"timeOffset":1},'
            b'{"line":{"name":"1","direction":"Ziel"}},'
            b'{"line":{"name":"1","direction":"Ziel"},"timeOffset":"bad"},'
            b'{"line":{"name":"1","direction":"Ziel"},"timeOffset":2,'
            b'"delay":30,"cancelled":true}]}'
        )
        station = Station(
            "Test",
            "Hamburg",
            (Route("1", "Ziel"),),
            "Master:1",
            "T",
        )
        result = client.departure_list(
            (station,),
            now=datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ),
        )
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0].cancelled)
        self.assertEqual(result[0].delay_seconds, 30)

    def test_ambiguous_station_mapping_omits_label(self) -> None:
        client = self.client_for(
            b'{"returnCode":"OK","departures":['
            b'{"line":{"name":"1","direction":"Ziel"},"timeOffset":2}]}'
        )
        stations = (
            Station("A", "Hamburg", (Route("1", "Ziel"),), "Master:1", "A"),
            Station("B", "Hamburg", (Route("1", "Ziel"),), "Master:2", "B"),
        )
        result = client.departure_list(
            stations,
            now=datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ),
        )
        self.assertEqual(result[0].station_label, "")


if __name__ == "__main__":
    unittest.main()
