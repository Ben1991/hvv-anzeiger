# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from hvv_display.preview import main


class PreviewTest(unittest.TestCase):
    def test_preview_command_writes_display_sized_png(self) -> None:
        with TemporaryDirectory() as directory:
            output = Path(directory) / "preview.png"
            with patch.object(sys, "argv", ["hvv-preview", str(output)]):
                main()

            with Image.open(output) as image:
                self.assertEqual(image.size, (320, 240))
                self.assertEqual(image.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
