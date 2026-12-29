"""The GIF file: every frame survives the trip, and the color table is stored once."""
import pathlib, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import numpy as np
from PIL import Image

import looks, scene

MAX_BYTES = 3_000_000                                  # it loads on every visit to the profile, phones included


def local_color_tables(data):
    """Walk the GIF's blocks and count the frames that carry their own color table."""
    size = lambda flags: 3 << ((flags & 7) + 1) if flags & 0x80 else 0
    i, tables, frames = 13 + size(data[10]), 0, 0
    while data[i] != 0x3B:
        if data[i] == 0x21: i += 2                         # extension
        else:                                              # frame
            frames += 1; tables += bool(data[i + 9] & 0x80); i += 10 + size(data[i + 9]) + 1
        while data[i]: i += data[i] + 1                    # skip the block's data
        i += 1
    return tables, frames


class GifFile(unittest.TestCase):
    def test_frames_color_tables_and_size(self):
        """Rain moves the most, a clear night the least."""
        for name in ("rainy night", "clear night"):
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                out = pathlib.Path(d, "header.gif")
                film = scene.render(looks.SCENES[name], looks.MESSAGE); film.save(out)
                self.assertLess(out.stat().st_size, MAX_BYTES)
                with Image.open(out) as gif:
                    self.assertEqual(gif.size, (768, 432))
                    self.assertEqual(local_color_tables(out.read_bytes()), (0, gif.n_frames))
                    shown = 0                              # identical frames in a row are stored once, with a longer time
                    for i in range(gif.n_frames):
                        gif.seek(i); got = np.asarray(gif.convert("RGB"))
                        for _ in range(gif.info["duration"] // scene.FRAME_MS):
                            want = film.rgb(shown).repeat(scene.SCALE, 0).repeat(scene.SCALE, 1)
                            self.assertTrue(np.array_equal(got, want), f"frame {shown}")
                            shown += 1
                    self.assertEqual(shown, scene.FRAMES)


if __name__ == "__main__":
    unittest.main()
