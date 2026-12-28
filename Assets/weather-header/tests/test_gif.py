"""The GIF file: every frame survives the trip, and the color table is stored once."""
import pathlib, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from PIL import Image

import scene
import update_header as uh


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
    def test_frames_and_color_tables(self):
        for tod, sky in (("night", "clear"), ("day", "snow")):
            with self.subTest(tod=tod, sky=sky), tempfile.TemporaryDirectory() as d:
                out = pathlib.Path(d, "header.gif")
                frames = scene.render(dict(tod=tod, sky=sky, moon=.3, hot=False), uh.STATUS, ("It's 72°F", "and a test."))
                scene.save_gif(frames, out)
                self.assertEqual(local_color_tables(out.read_bytes()), (0, scene.FRAMES))
                with Image.open(out) as gif:
                    self.assertEqual((gif.n_frames, gif.size), (scene.FRAMES, (768, 288)))
                    for i, want in enumerate(frames):
                        gif.seek(i)
                        got = gif.convert("RGB")
                        self.assertEqual(got.tobytes(), want.resize(got.size, Image.NEAREST).tobytes(), f"frame {i}")


if __name__ == "__main__":
    unittest.main()
