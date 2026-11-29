# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

from __future__ import annotations

import argparse
import logging
import math
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

from . import __version__
from .clock import in_night_shutdown
from .clock import time_is_synchronized as clock_is_synchronized
from .config import ConfigError, load_config
from .credentials import load_credentials
from .departure_cache import DepartureCache, departure_source
from .freshness import (
    MAX_REFRESH_BACKOFF_SECONDS as MAX_REFRESH_BACKOFF_SECONDS,
)
from .freshness import (
    departures_for_display,
    refresh_delay,
)
from .geofox import HAMBURG_TZ, GeofoxClient, GeofoxError
from .hardware import Ili9341Display
from .health import DisplayDiagnostics, HealthPublisher, health_path
from .models import Departure
from .network import wifi_connected
from .render import HEIGHT, WIDTH, board_state_key, render_board
from .service import SystemdNotifier
from .stations import resolve_stations

LOG = logging.getLogger(__name__)
SUCCESS_HEARTBEAT_SECONDS = 3600
DISPLAY_TICK_SECONDS = 15


def log_success(
    departure_count: int,
    *,
    now_monotonic: float,
    previous_heartbeat_at: float | None,
) -> float:
    """Log routine success at most hourly while retaining details at debug level."""
    if (
        previous_heartbeat_at is None
        or now_monotonic - previous_heartbeat_at >= SUCCESS_HEARTBEAT_SECONDS
    ):
        LOG.info("%d passende Abfahrten geladen", departure_count)
        return now_monotonic
    LOG.debug("%d passende Abfahrten geladen", departure_count)
    return previous_heartbeat_at


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HVV-Abfahrten auf einem ILI9341")
    parser.add_argument(
        "--config",
        default=os.environ.get("HVV_CONFIG", "config.json"),
        help="Pfad zur JSON-Konfiguration",
    )
    parser.add_argument(
        "--cache",
        default=os.environ.get("HVV_STATION_CACHE", "var/stations.json"),
        help="Pfad für automatisch gefundene Haltestellen-IDs",
    )
    parser.add_argument(
        "--departure-cache",
        default=os.environ.get("HVV_DEPARTURE_CACHE", "var/departures.json"),
        help="Pfad für den letzten erfolgreichen Abfahrtsstand",
    )
    parser.add_argument(
        "--credentials",
        default=os.environ.get("HVV_CREDENTIALS_FILE", "var/credentials.env"),
        help="Pfad zur Geofox-EnvironmentFile",
    )
    parser.add_argument("--once", action="store_true", help="Nur einmal aktualisieren")
    parser.add_argument("--health-file", help="Datei für den lokalen Gesundheitsstatus")
    parser.add_argument(
        "--output",
        help="PNG schreiben statt Hardware anzusteuern (hilfreich zur Diagnose)",
    )
    return parser.parse_args()


def update_board(
    departures: list[Departure],
    *,
    now: datetime,
    last_updated: datetime | None,
    stale: bool,
    error_message: str | None,
    wifi_is_connected: bool | None,
    max_rows: int,
    previous_state: tuple[object, ...] | None,
    output: str | None,
    display: Ili9341Display | None,
    time_is_synchronized: bool | None = True,
    night_shutdown: bool = False,
    time_mode: str = "countdown",
    minute_unit: str = "min",
    show_station_label: bool = True,
    retry_seconds: int | None = None,
) -> tuple[object, ...]:
    """Render and transfer a frame only when its visible content changed."""
    if night_shutdown:
        current_state: tuple[object, ...] = ("night-shutdown",)
    else:
        current_state = board_state_key(
            departures,
            now=now,
            last_updated=last_updated,
            stale=stale,
            error_message=error_message,
            wifi_is_connected=wifi_is_connected,
            max_rows=max_rows,
            time_is_synchronized=time_is_synchronized,
            time_mode=time_mode,
            minute_unit=minute_unit,
            show_station_label=show_station_label,
            retry_seconds=retry_seconds,
        )
    if current_state == previous_state:
        LOG.debug("Displayinhalt unverändert; Aktualisierung übersprungen")
        return current_state

    if night_shutdown:
        image = Image.new("RGB", (WIDTH, HEIGHT), "black")
    else:
        image = render_board(
            departures,
            now=now,
            last_updated=last_updated,
            stale=stale,
            error_message=error_message,
            wifi_is_connected=wifi_is_connected,
            max_rows=max_rows,
            time_is_synchronized=time_is_synchronized,
            time_mode=time_mode,
            minute_unit=minute_unit,
            show_station_label=show_station_label,
            retry_seconds=retry_seconds,
        )
    if output:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(output_path)
    elif display is not None:
        display.show(image)
    else:
        raise RuntimeError("Kein Display oder Ausgabepfad konfiguriert")
    return current_state


def run() -> int:
    LOG.info(
        "HVV-Anzeiger %s by Ben1991 (https://github.com/Ben1991/hvv-anzeiger) "
        "- Free for personal use only",
        __version__,
    )
    args = _arguments()
    notifier = SystemdNotifier()
    publisher = HealthPublisher(
        Path(args.health_file)
        if getattr(args, "health_file", None)
        else health_path(args.cache)
    )
    configuration_valid = False
    try:
        config_path = Path(args.config)
        credentials_path = Path(
            getattr(
                args,
                "credentials",
                os.environ.get("HVV_CREDENTIALS_FILE", "var/credentials.env"),
            )
        )
        config = load_config(config_path)
        configuration_valid = True
        departure_cache = DepartureCache(
            Path(
                getattr(
                    args,
                    "departure_cache",
                    os.environ.get(
                        "HVV_DEPARTURE_CACHE",
                        str(Path(args.cache).parent / "departures.json"),
                    ),
                )
            )
        )
        credentials = load_credentials(credentials_path)
        client = GeofoxClient(
            config.api.base_url,
            credentials.get("GEOFOX_USER", ""),
            credentials.get("GEOFOX_PASSWORD", ""),
            version=config.api.version,
            timeout=config.api.request_timeout_seconds,
            rate_limit_path=os.environ.get(
                "HVV_GEOFOX_RATE_LIMIT_FILE",
                str(departure_cache.path.with_name("geofox-rate-limit.json")),
            ),
        )
        display = None
        config_mtime_ns = config_path.stat().st_mtime_ns
        credentials_mtime_ns = (
            credentials_path.stat().st_mtime_ns if credentials_path.exists() else None
        )
    except (ConfigError, GeofoxError, RuntimeError, OSError) as exc:
        publisher.publish(
            configuration_valid=configuration_valid, service_running=False
        )
        LOG.error("%s", exc)
        return 2

    stopped = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    latest: list[Departure] = []
    stations = None
    last_updated: datetime | None = None
    cache_loaded_for: str | None = None
    consecutive_failures = 0
    last_error: str | None = None
    next_api_attempt_at = 0.0
    wifi_interface = os.environ.get("HVV_WIFI_INTERFACE", "wlan0")
    last_board_state: tuple[object, ...] | None = None
    last_success_heartbeat_at: float | None = None
    clock_confirmed = False
    configuration_valid = True
    error_kind = "none"
    rate_limit_until = 0.0
    health_values = {"configuration_valid": True}
    display_diagnostics = DisplayDiagnostics()
    # Replace an old process's healthy snapshot BEFORE SPI or network I/O can
    # block. No successful frame has been sent by this process yet.
    publisher.publish(
        configuration_valid=True, display_available=None,
        display_diagnostics=display_diagnostics.snapshot() if not args.output else None,
    )
    notifier.ready()
    while not stopped:
        now = datetime.now(HAMBURG_TZ)
        current_monotonic = time.monotonic()
        status_monotonic = current_monotonic
        notifier.ping_if_due(current_monotonic)
        try:
            current_config_mtime_ns = config_path.stat().st_mtime_ns
            current_credentials_mtime_ns = (
                credentials_path.stat().st_mtime_ns
                if credentials_path.exists()
                else None
            )
        except OSError:
            current_config_mtime_ns = config_mtime_ns
            current_credentials_mtime_ns = credentials_mtime_ns
        if (
            current_config_mtime_ns != config_mtime_ns
            or current_credentials_mtime_ns != credentials_mtime_ns
        ):
            try:
                new_config = load_config(config_path)
                new_credentials = load_credentials(credentials_path)
                display_changed = new_config.display != config.display
                config = new_config
                client = GeofoxClient(
                    config.api.base_url,
                    new_credentials.get("GEOFOX_USER", ""),
                    new_credentials.get("GEOFOX_PASSWORD", ""),
                    version=config.api.version,
                    timeout=config.api.request_timeout_seconds,
                    rate_limit_path=os.environ.get(
                        "HVV_GEOFOX_RATE_LIMIT_FILE",
                        str(departure_cache.path.with_name("geofox-rate-limit.json")),
                    ),
                )
                credentials_mtime_ns = current_credentials_mtime_ns
                config_mtime_ns = current_config_mtime_ns
                stations = None
                latest = []
                last_updated = None
                cache_loaded_for = None
                last_error = None
                consecutive_failures = 0
                next_api_attempt_at = 0.0
                last_board_state = None
                configuration_valid = True
                error_kind = "none"
                rate_limit_until = 0.0
                if display_changed and not args.output:
                    if display is not None:
                        display.close()
                    display = None
                LOG.info(
                    "Gespeicherte Konfiguration direkt übernommen%s",
                    "; Display wird neu initialisiert" if display_changed else "",
                )
            except (ConfigError, OSError) as exc:
                configuration_valid = False
                LOG.warning(
                    "Neue Konfiguration konnte nicht übernommen werden; "
                    "bisherige Werte bleiben aktiv: %s",
                    exc,
                )
        if not args.output and (display is None or not display.connected):
            if display_diagnostics.needs_recovery:
                display_diagnostics.recovery_started()
            try:
                if display is None:
                    display = Ili9341Display(config.display)
                display.initialize()
                LOG.info("Displaytreiber initialisiert")
            except (OSError, RuntimeError) as exc:
                display_diagnostics.failed("initialization", now)
                LOG.warning("Display ist nicht erreichbar: %s", exc)
        sync_probe = True if clock_confirmed else clock_is_synchronized()
        if sync_probe is True:
            clock_confirmed = True
        clock_ready = clock_confirmed
        source = departure_source(config)
        if clock_ready and cache_loaded_for != source:
            cached = departure_cache.load(source, now=now)
            if cached is not None:
                latest = cached.departures
                last_updated = cached.fetched_at.astimezone(HAMBURG_TZ)
            cache_loaded_for = source
        night_active = (
            clock_ready
            and config.night_shutdown.enabled
            and in_night_shutdown(
                now,
                config.night_shutdown.start,
                config.night_shutdown.end,
            )
        )

        if (
            clock_ready
            and not night_active
            and current_monotonic >= next_api_attempt_at
        ):
            new_rate_limit_seconds = None
            try:
                if stations is None:
                    stations = resolve_stations(
                        client,
                        config.stations,
                        args.cache,
                    )
                latest = client.departure_list(
                    stations,
                    now=now,
                    max_list=30,
                    max_time_offset=config.api.max_time_offset_minutes,
                )
                last_updated = now
                try:
                    departure_cache.save(latest, last_updated, source)
                except (OSError, ValueError) as cache_error:
                    LOG.warning(
                        "Abfahrtscache konnte nicht gespeichert werden: %s",
                        cache_error,
                    )
                last_error = None
                consecutive_failures = 0
                error_kind = "none"
                rate_limit_until = 0.0
                last_success_heartbeat_at = log_success(
                    len(latest),
                    now_monotonic=current_monotonic,
                    previous_heartbeat_at=last_success_heartbeat_at,
                )
            except GeofoxError as exc:
                last_error = str(exc)
                consecutive_failures += 1
                retry_after_seconds = exc.retry_after_seconds
                error_kind = (
                    "authentication" if exc.http_status in (401, 403) else exc.kind
                )
                if exc.http_status == 429 or exc.kind == "rate_limit":
                    error_kind = "rate_limit"
                    new_rate_limit_seconds = (
                        retry_after_seconds or config.api.refresh_seconds
                    )
                LOG.warning("Aktualisierung fehlgeschlagen: %s", exc)
            else:
                retry_after_seconds = None

            api_delay = refresh_delay(
                config.api.refresh_seconds,
                consecutive_failures,
                retry_after_seconds,
            )
            status_monotonic = time.monotonic()
            next_api_attempt_at = status_monotonic + api_delay
            if new_rate_limit_seconds is not None:
                rate_limit_until = status_monotonic + new_rate_limit_seconds
            if consecutive_failures:
                LOG.info("Nächster Geofox-Versuch in %d Sekunden", api_delay)

        wifi_state = None if night_active else wifi_connected(wifi_interface)
        visible_error = last_error
        if not clock_ready:
            visible_error = "Systemzeit ist noch nicht synchronisiert"
        visible_departures = departures_for_display(
            latest,
            now=now,
            last_updated=last_updated,
            stale=visible_error is not None,
            max_stale_age_minutes=config.api.max_stale_age_minutes,
        )
        display_available = False
        if args.output or (display is not None and display.connected):
            display_operation = "reset"
            try:
                if display is not None and display.recover_if_due():
                    display_diagnostics.recovery_started()
                    # A reset erases controller state. Redraw even an unchanged
                    # frame (including the black frame during night shutdown).
                    last_board_state = None
                display_operation = "transfer"
                last_board_state = update_board(
                    visible_departures,
                    now=now,
                    last_updated=last_updated,
                    stale=visible_error is not None,
                    error_message=visible_error,
                    wifi_is_connected=wifi_state,
                    max_rows=config.api.max_departures,
                    previous_state=last_board_state,
                    output=args.output,
                    display=display,
                    time_is_synchronized=clock_ready,
                    night_shutdown=night_active,
                    time_mode=config.display.time_mode,
                    minute_unit=config.display.minute_unit,
                    show_station_label=config.display.show_station_label,
                    retry_seconds=(
                        max(0, math.ceil(next_api_attempt_at - status_monotonic))
                        if visible_error is not None and not visible_departures
                        else None
                    ),
                )
                display_available = True
                display_diagnostics.frame_succeeded(now)
            except (OSError, RuntimeError) as exc:
                if not args.output:
                    if display_operation == "reset":
                        display_diagnostics.recovery_started()
                    display_diagnostics.failed(display_operation, now)
                LOG.warning(
                    "Displayoperation %s fehlgeschlagen; erneuter Versuch folgt: %s",
                    display_operation,
                    exc,
                )
                if display is not None:
                    display.disconnect()
                last_board_state = None

        health_values = {
            "configuration_valid": configuration_valid,
            "network_connected": wifi_state,
            "clock_synchronized": clock_ready,
            "display_available": display_available,
            "display_diagnostics": (
                display_diagnostics.snapshot() if not args.output else None
            ),
            "night_shutdown": night_active,
            "last_successful_fetch": last_updated,
            "consecutive_failures": consecutive_failures,
            "error_kind": error_kind,
            "retry_seconds": max(0, math.ceil(next_api_attempt_at - status_monotonic)),
            "rate_limit_seconds": max(
                0, math.ceil(rate_limit_until - status_monotonic)
            ),
            "refresh_seconds": min(config.api.refresh_seconds, DISPLAY_TICK_SECONDS),
            "max_data_age_seconds": config.api.max_stale_age_minutes * 60,
        }
        publisher.publish(**health_values)
        if args.once:
            publisher.publish(**health_values, service_running=False)
            if display is not None:
                display.close()
            return 0 if clock_ready and last_error is None and display_available else 1
        deadline = time.monotonic() + min(
            config.api.refresh_seconds, DISPLAY_TICK_SECONDS
        )
        while not stopped:
            sleep_now = time.monotonic()
            if sleep_now >= deadline:
                break
            notifier.ping_if_due(sleep_now)
            try:
                if config_path.stat().st_mtime_ns != config_mtime_ns or (
                    credentials_path.exists()
                    and credentials_path.stat().st_mtime_ns != credentials_mtime_ns
                ):
                    break
            except OSError:
                pass
            time.sleep(min(1.0, deadline - sleep_now))
    publisher.publish(**health_values, service_running=False)
    if display is not None:
        display.close()
    return 0


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    sys.exit(run())


if __name__ == "__main__":
    main()
