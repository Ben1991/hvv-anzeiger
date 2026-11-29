# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import unittest

from hvv_display.models import Route, Station


class ModelsTest(unittest.TestCase):
    def test_station_requires_resolved_geofox_id(self) -> None:
        station = Station("Test", "Hamburg", (Route("1", "Ziel"),))
        with self.assertRaisesRegex(ValueError, "noch keine Geofox-ID"):
            station.as_geofox_name()


if __name__ == "__main__":
    unittest.main()
