# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import base64
import hashlib
import hmac
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from hvv_display.geofox import (
    HAMBURG_TZ,
    MAX_LINE_OPTIONS,
    MAX_ROUTE_STATION_SUGGESTIONS,
    GeofoxClient,
    GeofoxError,
    line_options_for_station,
    line_route_options_for_station,
    line_route_stations,
    normalize,
    route_matches,
    vehicle_type_label,
)
from hvv_display.models import LineRouteOption, Route, Station


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.body if size < 0 else self.body[:size]


class GeofoxClientTest(unittest.TestCase):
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

    def test_signature_is_hmac_sha1_base64_of_exact_body(self) -> None:
        client = GeofoxClient("https://example.test", "user", "secret")
        body = client.encode_body({"version": 63, "name": "Straße"})
        expected = base64.b64encode(
            hmac.new(b"secret", body, hashlib.sha1).digest()
        ).decode("ascii")
        self.assertEqual(client.signature(body), expected)
        self.assertIn("Straße".encode(), body)

    def test_http_400_body_return_code_is_exposed_as_geofox_error(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/find",
            400,
            "Bad Request",
            {},
            io.BytesIO(b'{"returnCode":"DEST_NOT_FOUND"}'),
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",  # noqa: S106
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )

        with self.assertRaises(GeofoxError) as raised:
            client._post("find", {"version": 63})

        self.assertEqual(str(raised.exception), "Zielstation wurde nicht gefunden.")
        self.assertEqual(raised.exception.return_code, "DEST_NOT_FOUND")
        self.assertEqual(raised.exception.http_status, 400)

    def test_route_matching_handles_spelling_variants(self) -> None:
        routes = (Route("384", "Elbgaustrasse"), Route("U2", ""))
        self.assertTrue(route_matches("384", "S Elbgaustraße", routes))
        self.assertFalse(route_matches("184", "S Elbgaustraße", routes))
        self.assertTrue(route_matches("U2", "Niendorf Nord", routes))
        self.assertFalse(
            route_matches(
                "U2", "Niendorf Nord", (Route("U2", "", "line:U2"),), "line:5"
            )
        )
        self.assertEqual(normalize("Recknitzstraße"), "recknitzstrasse")

    def test_line_options_filter_by_station_and_expose_vehicle_metadata(self) -> None:
        lines = [
            {
                "id": "line:5",
                "name": "5",
                "type": {"simpleType": "BUS"},
                "carrierNameShort": "HHA",
                "sublines": [
                    {
                        "vehicleType": "METROBUS",
                        "stationSequence": [{"id": "Master:1"}],
                    }
                ],
            },
            {
                "id": "line:U2",
                "name": "U2",
                "type": {"simpleType": "TRAIN"},
                "sublines": [
                    {
                        "vehicleType": {"simpleType": "UBAHN"},
                        "stationSequence": [{"id": "Master:1"}],
                    }
                ],
            },
            {
                "id": "line:S1",
                "name": "S1",
                "sublines": [
                    {
                        "vehicleType": "SBAHN",
                        "stationSequence": [{"id": "Master:2"}],
                    }
                ],
            },
            {"id": "gone", "name": "Gone", "exists": False, "sublines": []},
            {"id": "no-sequence", "name": "No", "sublines": []},
            {
                "id": "unknown",
                "name": "X",
                "sublines": [
                    {"stationSequence": [{"id": "Master:1"}]},
                ],
            },
            {"id": "", "name": "Empty", "sublines": []},
            {"id": "no-name", "name": "", "sublines": []},
            {"id": "tuple-sequence", "name": "Tuple", "sublines": ()},
            {
                "id": "bad-subline",
                "name": "Bad",
                "sublines": ["not an object"],
            },
            {
                "id": "line:5",
                "name": "Duplicate",
                "sublines": [
                    {
                        "vehicleType": "BUS",
                        "stationSequence": [{"id": "Master:1"}],
                    }
                ],
            },
        ]
        options = line_options_for_station(lines, "Master:1")
        self.assertEqual([option.name for option in options], ["5", "U2", "X"])
        self.assertEqual(options[0].product, "METROBUS")
        self.assertEqual(options[0].product_label, "MetroBus")
        self.assertEqual(options[0].carrier, "HHA")
        self.assertEqual(options[1].product_label, "U-Bahn")
        self.assertEqual(options[2].product, "UNKNOWN")
        self.assertEqual(options[2].product_label, "Unbekanntes Verkehrsmittel")
        self.assertEqual(line_options_for_station(None, "Master:1"), ())
        self.assertEqual(vehicle_type_label("FAEHRE"), "Fähre")
        self.assertEqual(
            vehicle_type_label("not-a-real-type"), "Unbekanntes Verkehrsmittel"
        )

        limited = [
            {
                "id": f"line:{index}",
                "name": str(index),
                "sublines": [
                    {
                        "vehicleType": "BUS",
                        "stationSequence": [{"id": "Master:1"}],
                    }
                ],
            }
            for index in range(MAX_LINE_OPTIONS + 1)
        ]
        self.assertEqual(
            len(line_options_for_station(limited, "Master:1")), MAX_LINE_OPTIONS
        )

    def test_line_route_options_build_direction_branches_and_station_suggestions(
        self,
    ) -> None:
        lines = [
            {
                "id": "line:U2",
                "name": "U2",
                "sublines": [
                    {
                        "stationSequence": [
                            {"id": "Master:1", "name": "Jungfernstieg"},
                            {"id": "Master:2", "name": "Niendorf Markt"},
                            {"id": "Master:3", "name": "Niendorf Nord"},
                        ]
                    },
                    {
                        "stationSequence": [
                            {"id": "Master:1", "name": "Jungfernstieg"},
                            {"id": "Master:4", "name": "Mümmelmannsberg"},
                        ]
                    },
                    {
                        "stationSequence": [
                            {"id": "Master:1", "name": "Jungfernstieg"},
                            {"id": "Master:2", "name": "Niendorf Markt"},
                            {"id": "Master:3", "name": "Niendorf Nord"},
                        ]
                    },
                    {"stationSequence": [{"id": "Master:1", "name": "Endstation"}]},
                ],
            }
        ]
        options = line_route_options_for_station(lines, "line:U2", "Master:1")
        self.assertEqual(
            [option.label for option in options],
            ["Richtung Niendorf Nord", "Richtung Mümmelmannsberg"],
        )
        self.assertEqual(
            options[0].station_ids,
            ("Master:2", "Master:3"),
        )
        self.assertEqual(
            line_route_stations(options, "Nord"),
            ({"id": "Master:3", "name": "Niendorf Nord"},),
        )
        self.assertEqual(
            line_route_options_for_station(lines, "missing", "Master:1"), ()
        )
        self.assertEqual(
            line_route_options_for_station(None, "line:U2", "Master:1"), ()
        )
        self.assertEqual(
            line_route_options_for_station(
                [{"id": "line:bad", "sublines": {}}], "line:bad", "Master:1"
            ),
            (),
        )
        self.assertEqual(
            line_route_options_for_station(
                [{"id": "line:bad", "sublines": [None, {"stationSequence": {}}]}],
                "line:bad",
                "Master:1",
            ),
            (),
        )

        many = [
            {
                "stationSequence": [
                    {"id": "Master:1"},
                    {"id": f"Master:{index + 10}"},
                ]
            }
            for index in range(MAX_LINE_OPTIONS + 1)
        ]
        self.assertEqual(
            len(
                line_route_options_for_station(
                    [{"id": "line:many", "sublines": many}],
                    "line:many",
                    "Master:1",
                )
            ),
            MAX_LINE_OPTIONS,
        )
        suggestions = line_route_stations(
            (
                LineRouteOption(
                    "line:U2",
                    "Richtung Ende",
                    tuple(
                        f"Master:{index}"
                        for index in range(MAX_ROUTE_STATION_SUGGESTIONS)
                    ),
                    tuple(
                        (f"Master:{index}", f"Station {index}")
                        for index in range(MAX_ROUTE_STATION_SUGGESTIONS)
                    ),
                ),
            )
        )
        self.assertEqual(len(suggestions), MAX_ROUTE_STATION_SUGGESTIONS)

    def test_list_lines_requests_all_sublines(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","dataReleaseID":"release-1",'
            b'"lines":[{"id":"line:5","name":"5","sublines":[]}]} '
        )
        requests = []

        def urlopen(request, **_kwargs):
            requests.append(json.loads(request.data.decode("utf-8")))
            return response

        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=urlopen,
        )
        self.assertEqual(client.list_lines()[0]["name"], "5")
        self.assertEqual(requests[0]["dataReleaseID"], "")
        self.assertEqual(requests[0]["withSublines"], True)
        self.assertEqual(requests[0]["modificationTypes"], ["MAIN", "SEQUENCE"])

        invalid = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: FakeResponse(
                b'{"returnCode":"OK","lines":{}}'
            ),
        )
        with self.assertRaisesRegex(GeofoxError, "Linienliste"):
            invalid.list_lines()

        missing = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: FakeResponse(
                b'{"returnCode":"OK"}'
            ),
        )
        self.assertEqual(missing.list_lines(), [])

        line_options = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: FakeResponse(
                b'{"returnCode":"OK","lines":[]}'
            ),
        )
        self.assertEqual(line_options.line_options("Master:1"), ())
        self.assertEqual(
            line_options.line_route_options("Master:1", "line:5"), ()
        )
        self.assertEqual(
            line_options.line_route_stations("Master:1", "line:5"), ()
        )

    def test_find_stations_returns_service_types_for_follow_up_flow(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","results":[{"type":"STATION","id":"Master:1",'
            b'"name":"Jungfernstieg","city":"Hamburg","combinedName":"Hamburg, '
            b'Jungfernstieg",'
            b'"serviceTypes":["BUS","UBAHN","SBAHN"]}]}'
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: response,
        )
        result = client.find_stations("Jungfernstieg", "Hamburg")
        self.assertEqual(result[0]["id"], "Master:1")
        self.assertEqual(result[0]["serviceTypes"], ["BUS", "UBAHN", "SBAHN"])

    def test_http_200_with_geofox_error_is_not_success(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"ERROR_CN_TOO_MANY","errorDevInfo":"internal stack"}'
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: response,
        )
        with self.assertRaises(GeofoxError) as raised:
            client.find_stations("Ha", "Hamburg")
        self.assertEqual(raised.exception.return_code, "ERROR_CN_TOO_MANY")
        self.assertEqual(raised.exception.kind, "validation")
        self.assertNotIn("internal stack", str(raised.exception))

    def test_error_text_is_sanitized_and_dev_info_is_hidden(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"ERROR_TEXT","errorText":"Ung\u00fcltig\\n'
            b'bitte pr\u00fcfen",'
            b'"errorDevInfo":"secret internal details"}'
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: response,
        )
        with self.assertRaises(GeofoxError) as raised:
            client.find_stations("Test", "Hamburg")
        self.assertNotIn("secret internal details", str(raised.exception))
        self.assertNotIn("\n", str(raised.exception))

    def test_429_exposes_retry_after_and_updates_global_backoff(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test", 429, "Too Many", {"Retry-After": "3"}, None
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )
        with self.assertRaises(GeofoxError) as raised:
            client.find_stations("Test", "Hamburg")
        self.assertEqual(raised.exception.retry_after_seconds, 3)
        self.assertEqual(raised.exception.http_status, 429)
        state = json.loads(
            (Path(self.temporary.name) / "gate.json").read_text(encoding="ascii")
        )
        self.assertGreater(state["retry_until"], time.time())

    def test_rate_limit_is_shared_across_client_instances(self) -> None:
        response = FakeResponse(b'{"returnCode":"OK","results":[]}')
        first = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=1.05,
            urlopen=lambda *_args, **_kwargs: response,
        )
        second = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=1.05,
            urlopen=lambda *_args, **_kwargs: response,
        )
        first.find_stations("Test", "Hamburg")
        started = time.time()
        second.find_stations("Test", "Hamburg")
        self.assertGreaterEqual(time.time() - started, 1.0)

    def test_request_gate_serializes_two_service_processes(self) -> None:
        gate = Path(self.temporary.name) / "shared-gate.json"
        timestamps = Path(self.temporary.name) / "requests.txt"
        code = f'''\
import time
from hvv_display.geofox import GeofoxClient
class Response:
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, _size=-1): return b'{{"returnCode":"OK","results":[]}}'
def send(_request, **_kwargs):
    with open({str(timestamps)!r}, "a", encoding="ascii") as output:
        output.write(f"{{time.time()}}\\n")
        output.flush()
    time.sleep(0.12)
    return Response()
GeofoxClient("https://example.test", "user", "secret",
             min_request_interval=0.1, urlopen=send,
             rate_limit_path={str(gate)!r}).find_stations("Test", "Hamburg")
'''
        processes = [
            subprocess.Popen(  # noqa: S603 - executes the test's fixed Python snippet
                [sys.executable, "-c", code], env=os.environ.copy()
            )
            for _ in range(2)
        ]
        self.assertEqual([process.wait(timeout=5) for process in processes], [0, 0])
        sent_at = [float(value) for value in timestamps.read_text().splitlines()]
        self.assertEqual(len(sent_at), 2)
        self.assertGreaterEqual(abs(sent_at[1] - sent_at[0]), 0.1)

    def test_request_gate_replaces_invalid_persisted_state(self) -> None:
        gate = Path(self.temporary.name) / "invalid-gate.json"
        for invalid_state in (b"{", b"[]", b'{"last_request_at":"bad"}'):
            with self.subTest(invalid_state=invalid_state):
                gate.write_bytes(invalid_state)
                client = GeofoxClient(
                    "https://example.test",
                    "user",
                    "secret",
                    min_request_interval=0,
                    rate_limit_path=str(gate),
                    urlopen=lambda *_args, **_kwargs: FakeResponse(
                        b'{"returnCode":"OK","results":[]}'
                    ),
                )
                client.find_stations("Test", "Hamburg")
                state = json.loads(gate.read_text())
                self.assertGreater(state["last_request_at"], 0)

    def test_requests_are_serialized_across_client_instances(self) -> None:
        response = FakeResponse(b'{"returnCode":"OK","results":[]}')
        first_entered = threading.Event()
        second_entered = threading.Event()
        release_first = threading.Event()
        state_lock = threading.Lock()
        active_requests = 0
        maximum_parallel_requests = 0

        def urlopen(_request, **_kwargs):
            nonlocal active_requests, maximum_parallel_requests
            with state_lock:
                active_requests += 1
                maximum_parallel_requests = max(
                    maximum_parallel_requests, active_requests
                )
                is_first = not first_entered.is_set()
                if is_first:
                    first_entered.set()
                else:
                    second_entered.set()
            if is_first:
                self.assertTrue(release_first.wait(2))
            with state_lock:
                active_requests -= 1
            return response

        clients = [
            GeofoxClient(
                "https://example.test",
                "user",
                "secret",
                min_request_interval=0,
                urlopen=urlopen,
            )
            for _ in range(2)
        ]
        errors: list[BaseException] = []

        def request(client: GeofoxClient) -> None:
            try:
                client.find_stations("Test", "Hamburg")
            except BaseException as exc:  # pragma: no cover - assertion helper
                errors.append(exc)

        first = threading.Thread(target=request, args=(clients[0],))
        second = threading.Thread(target=request, args=(clients[1],))
        first.start()
        self.assertTrue(first_entered.wait(2))
        second.start()
        self.assertFalse(second_entered.wait(0.1))
        self.assertEqual(maximum_parallel_requests, 1)
        release_first.set()
        first.join(2)
        second.join(2)

        self.assertFalse(first.is_alive() or second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(maximum_parallel_requests, 1)

    def test_departures_are_filtered_and_sorted(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","departures":['
            b'{"line":{"name":"186","direction":"S Othmarschen"},'
            b'"timeOffset":9,"delay":120},'
            b'{"line":{"name":"1","direction":"Anderswo"},"timeOffset":2},'
            b'{"line":{"name":"21","direction":"U Niendorf Nord"},'
            b'"station":{"id":"Master:2"},"timeOffset":4},'
            b'{"line":{"name":"21","direction":"U Niendorf Nord"},'
            b'"station":{"id":"Master:1"},"timeOffset":1}]}'
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: response,
        )
        stations = (
            Station(
                "Weistritzstraße",
                "Hamburg",
                (Route("186", "S Othmarschen"),),
                "Master:1",
            ),
            Station(
                "Recknitzstraße",
                "Hamburg",
                (Route("21", "U Niendorf Nord"),),
                "Master:2",
            ),
        )
        now = datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        result = client.departure_list(stations, now=now)
        self.assertEqual([departure.line for departure in result], ["21", "186"])
        self.assertEqual(result[0].departure_time.strftime("%H:%M"), "12:04")
        self.assertEqual(result[1].departure_time.strftime("%H:%M"), "12:11")

    def test_departures_support_multimodal_line_ids_without_bus_restriction(
        self,
    ) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","departures":['
            b'{"line":{"name":"U2","direction":"Niendorf Nord",'
            b'"type":"UBAHN"},"timeOffset":4},'
            b'{"line":{"name":"5","direction":"Burgwedel",'
            b'"type":"BUS"},"timeOffset":6}]}'
        )
        requests = []

        def urlopen(request, **_kwargs):
            requests.append(json.loads(request.data.decode("utf-8")))
            return response

        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=urlopen,
        )
        station = Station(
            "Jungfernstieg",
            "Hamburg",
            (
                Route("U2", "", "line:U2", "UBAHN"),
                Route("5", "", "line:5", "BUS"),
            ),
            "Master:1",
        )
        result = client.departure_list(
            (station,), now=datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        )
        self.assertEqual([departure.line for departure in result], ["U2", "5"])
        self.assertEqual([departure.product for departure in result], ["UBAHN", "BUS"])
        self.assertNotIn("serviceTypes", requests[0])
        self.assertEqual(
            requests[0]["filter"],
            [
                {"serviceID": "line:U2", "serviceName": "U2"},
                {"serviceID": "line:5", "serviceName": "5"},
            ],
        )

    def test_departures_serialize_direction_and_destination_filters(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","departures":[{"line":{"id":"line:U2",'
            b'"name":"U2","direction":"Niendorf Markt"},"timeOffset":4}]}'
        )
        requests = []

        def urlopen(request, **_kwargs):
            requests.append(json.loads(request.data.decode("utf-8")))
            return response

        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=urlopen,
        )
        station = Station(
            "Jungfernstieg",
            "Hamburg",
            (
                Route(
                    "U2",
                    "Richtung Niendorf Nord",
                    "line:U2",
                    "UBAHN",
                    "direction",
                    ("Master:2", "Master:3"),
                ),
                Route(
                    "U2",
                    "Niendorf Markt",
                    "line:U2",
                    "UBAHN",
                    "destination",
                    ("Master:2",),
                ),
                Route(
                    "U2",
                    "Richtung Niendorf Nord",
                    "line:U2",
                    "UBAHN",
                    "direction",
                    ("Master:2", "Master:3"),
                ),
            ),
            "Master:1",
        )
        result = client.departure_list(
            (station,), now=datetime(2026, 7, 27, 12, 0, tzinfo=HAMBURG_TZ)
        )
        self.assertEqual([departure.line for departure in result], ["U2"])
        self.assertEqual(
            requests[0]["filter"],
            [
                {
                    "serviceID": "line:U2",
                    "serviceName": "U2",
                    "stationIDs": ["Master:2", "Master:3"],
                },
                {
                    "serviceID": "line:U2",
                    "serviceName": "U2",
                    "stationIDs": ["Master:2"],
                },
            ],
        )

    def test_offset_uses_real_minutes_across_daylight_saving_change(self) -> None:
        response = FakeResponse(
            b'{"returnCode":"OK","departures":[{"line":{"name":"21",'
            b'"direction":"U Niendorf Nord"},"timeOffset":60}]}'
        )
        client = GeofoxClient(
            "https://example.test",
            "user",
            "secret",
            min_request_interval=0,
            urlopen=lambda *_args, **_kwargs: response,
        )
        station = Station(
            "Recknitzstraße", "Hamburg", (Route("21", "U Niendorf Nord"),), "Master:2"
        )
        now = datetime(2026, 3, 29, 1, 30, tzinfo=HAMBURG_TZ)
        result = client.departure_list((station,), now=now)
        self.assertEqual(result[0].departure_time.strftime("%H:%M %z"), "03:30 +0200")


if __name__ == "__main__":
    unittest.main()
