# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

from __future__ import annotations

import math
from datetime import datetime

TIME_MODES = ("countdown", "departure_time")
MINUTE_UNITS = ("min", "m", "none")


def minutes_until(departure_time: datetime, now: datetime) -> int:
    """Return a non-negative, display-friendly countdown in whole minutes."""
    return max(0, math.ceil((departure_time - now).total_seconds() / 60))


def format_departure_time(
    departure_time: datetime,
    now: datetime,
    *,
    time_mode: str = "countdown",
    minute_unit: str = "min",
    cancelled: bool = False,
) -> str:
    """Format one effective departure time for every presentation surface."""
    if cancelled:
        return "AUS"
    if time_mode == "departure_time":
        return departure_time.strftime("%H:%M")
    minutes = minutes_until(departure_time, now)
    if minutes == 0:
        return "sofort"
    if minute_unit == "none":
        return str(minutes)
    return f"{minutes} {minute_unit}"
