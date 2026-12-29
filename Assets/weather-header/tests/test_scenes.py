"""The look of every kind of weather is kept in looks.json, as a grid of average colors.

If you change the drawing on purpose, look at the new pictures and then run this file directly to store them:
  python Assets/weather-header/tests/test_scenes.py
"""
import json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import numpy as np

import looks, scene, street
import update_header as uh
from font import BIG, SMALL, text_width
from sprites import ICONS

STORED = HERE / "looks.json"
TOLERANCE = 5                                        # of 255


class EveryWeatherLooksTheSame(unittest.TestCase):
    def test_against_the_stored_looks(self):
        stored = json.loads(STORED.read_text())
        self.assertEqual(set(stored), set(looks.SCENES))
        for name in looks.SCENES:
            with self.subTest(name):
                self.assertLessEqual(np.abs(looks.grid(name) - np.array(stored[name])).max(), TOLERANCE)

    def test_no_two_look_alike(self):
        grids = {name: looks.grid(name) for name in looks.SCENES}
        for a in grids:
            for b in grids:
                if a < b:
                    with self.subTest(a=a, b=b): self.assertGreater(np.abs(grids[a] - grids[b]).max(), TOLERANCE)


class Weather(unittest.TestCase):
    def test_the_picture_moves_and_the_loop_has_no_seam(self):
        for sky in ("rain", "snow"):
            with self.subTest(sky):
                f = scene.render(looks.SCENES[{"rain": "rainy night", "snow": "snowy day"}[sky]], looks.MESSAGE, scene.FRAMES + 1).frames
                self.assertFalse(np.array_equal(f[0], f[8]))
                self.assertTrue(np.array_equal(f[0], f[scene.FRAMES]))

    def test_snow_covers_the_street(self):
        brightness = lambda name: looks.film(name).rgb(0)[110:154, 200:330].mean()
        self.assertGreater(brightness("snowy day"), brightness("cloudy day") + 40)
        self.assertGreater(brightness("snowy night"), brightness("cloudy night") + 15)

    def test_rain_and_fog_wet_the_street_and_haze_does_not(self):
        """On a wet street the reflections ripple, so the ground changes from one drawing to the next."""
        for name, wet in (("rainy night", True), ("foggy day", True), ("foggy night", True), ("hazy day", False), ("hazy night", False)):
            with self.subTest(name):
                f = looks.film(name).frames
                patch = lambda a: a[130:154, 200:300]
                self.assertEqual(not np.array_equal(patch(f[0]), patch(f[4])), wet)

    def test_the_moon_grows_and_shrinks_on_the_right_side(self):
        def lit(phase):
            img = np.zeros((40, scene.W, 3)); scene.moon(img, phase)
            x, _ = scene.SKY_XY; bright = img.mean(2) > .6
            return bright[:, :x].sum(), bright[:, x + 1:].sum()
        self.assertEqual(sum(lit(0)), 0)
        self.assertGreater(lit(.2)[1], 0); self.assertEqual(lit(.2)[0], 0)      # waxing: lit on the right
        self.assertGreater(lit(.8)[0], 0); self.assertEqual(lit(.8)[1], 0)      # waning: lit on the left
        self.assertAlmostEqual(*lit(.5), delta=3)

    def test_sun_moon_and_words_have_room(self):
        light, _, _, _, _, sky = street.render(looks.SCENES["clear night"])
        x, y = scene.SKY_XY
        self.assertTrue(sky[y - 6:y + 7, x - 6:x + 7].all())


class Words(unittest.TestCase):
    def test_every_character_is_hand_drawn(self):
        text = "".join(a + b for lines in uh.LINES.values() for a, b in lines) + scene.NAME + "0123456789-"
        text += "".join(uh.phase_words(i / 8) for i in range(8))
        for ch in sorted(set(text) - set(" {}")):
            with self.subTest(ch): self.assertIn(ch, BIG)
        for ch in sorted(set(scene.TAGLINE + "".join(scene.VERBS) + "".join(line[2] for line in scene.SCRIPT)) - {" "}):
            with self.subTest(ch): self.assertIn(ch, SMALL)

    def test_no_two_letters_look_the_same(self):
        for font in (SMALL, BIG):
            drawn = {}
            for ch, rows in font.items(): self.assertNotIn(tuple(rows), drawn, (ch, drawn.get(tuple(rows)))); drawn[tuple(rows)] = ch

    def test_a_missing_character_is_named(self):
        with self.assertRaisesRegex(ValueError, "'Z'"): text_width("Z")

    def test_every_line_fits_beside_the_cathedral(self):
        """At ordinary temperatures no line may be skipped for being too wide."""
        for key, lines in uh.LINES.items():
            for pair in lines:
                for i in range(8):
                    for text in pair:
                        text = text.format(t=88, fl=108, phase=uh.phase_words(i / 8))
                        with self.subTest(key=key, text=text):
                            self.assertLessEqual(text_width(text), scene.MAX_SPEECH_PX)

    def test_the_script_uses_real_verbs_and_slots(self):
        for _, verb, thing, slot, (x, y) in scene.SCRIPT:
            self.assertIn(verb, scene.VERBS); self.assertTrue(0 <= x < scene.W and 0 <= y < scene.H)
            if slot is not None: self.assertEqual(list(ICONS)[slot], thing)


if __name__ == "__main__":
    STORED.write_text("{\n" + ",\n".join(f"{json.dumps(n)}: {json.dumps(looks.grid(n).tolist(), separators=(',', ':'))}" for n in looks.SCENES) + "\n}\n")
