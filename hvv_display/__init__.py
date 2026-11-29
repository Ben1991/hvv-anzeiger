# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

"""HVV departure display."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    __version__ = version("hvv-anzeiger")
except PackageNotFoundError:
    __version__ = (
        Path(__file__).resolve().parents[1] / "esphome" / "VERSION"
    ).read_text(encoding="ascii").strip()
