import os
import struct
import tempfile
import unittest

import main


class TestEntry(unittest.TestCase):
    def test_render_writes_valid_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "entry.png")
            self.assertEqual(main.main([path]), 0)
            with open(path, "rb") as f:
                data = f.read()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(data[12:16], b"IHDR")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (1024, 1024))
        self.assertLessEqual(len(data), 1024 * 1024)

    def test_scene_has_rich_palette(self):
        rgb = main.render()
        self.assertEqual(len(rgb), 1024 * 1024 * 3)
        colors = {rgb[i:i + 3] for i in range(0, len(rgb), 3 * 997)}
        self.assertGreater(len(colors), 40)


if __name__ == "__main__":
    unittest.main()
